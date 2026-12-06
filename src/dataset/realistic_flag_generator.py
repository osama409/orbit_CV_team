"""
ORBIT UAV Realistic Synthetic Flag Dataset Generator
ICMTC 2026 Multi-Rotors Challenge (UAVC-9) - Mission 2

Generates a 1280x1280 YOLO detection dataset from verified real aerial desert
backgrounds (October_Airport_Drone_Dataset/real_images/similar_egyptian_deserts/dataset)
without modifying any original background files.

Key competition & physics modeling:
- 4 selected flags: egypt, saudi_arabia, uae, kuwait (2:1 aspect ratio, Annex C.2)
- 50m - 100m AGL Siyi A8 Mini scale -> 45 - 95 px flag length in 1280x1280 frames
- Photorealistic cloth compositing: natural fabric tone compression, 3D sun-synced
  cloth wrinkles, micro-relief edge waviness, optional corner anchor pebbles,
  tight contact ambient occlusion, local illumination & sharpness/noise matching
- Zero-leakage stratified train/val split by source background image
- Multi-flag scenes (0 to 4 flags per frame, including full 4-flag Mission 2 views)
"""

from __future__ import annotations

import argparse
import csv
import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import yaml


FLAG_CLASSES = ["egypt", "saudi_arabia", "uae", "kuwait"]


@dataclass
class BackgroundInfo:
    """Metadata and disk path for one real aerial background image."""

    path: Path
    filename: str
    source_name: str
    terrain_category: str
    gsd_cm_px: float
    width: int
    height: int


def _load_background_catalog(
    bg_dir: Path, metadata_csv: Path
) -> list[BackgroundInfo]:
    """Loads all background images in bg_dir paired with GSD metadata."""
    meta_by_name: dict[str, dict[str, str]] = {}
    if metadata_csv.exists():
        with metadata_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                meta_by_name[row["filename"]] = row

    exts = {".jpg", ".jpeg", ".png"}
    catalog: list[BackgroundInfo] = []
    for p in sorted(bg_dir.iterdir()):
        if not p.is_file() or p.suffix.lower() not in exts:
            continue
        row = meta_by_name.get(p.name, {})
        gsd_raw = row.get("gsd", "2.00 cm/px")
        try:
            gsd_val = float(str(gsd_raw).split()[0])
        except Exception:
            gsd_val = 2.0
        w = int(row["image_width"]) if str(row.get("image_width", "")).isdigit() else 0
        h = int(row["image_height"]) if str(row.get("image_height", "")).isdigit() else 0
        if w == 0 or h == 0:
            im = cv2.imread(str(p), cv2.IMREAD_COLOR)
            if im is None:
                continue
            h, w = im.shape[:2]
        catalog.append(
            BackgroundInfo(
                path=p,
                filename=p.name,
                source_name=row.get("source_name", "Unknown"),
                terrain_category=row.get("terrain_category", "Unknown"),
                gsd_cm_px=gsd_val,
                width=w,
                height=h,
            )
        )
    return catalog


def _stratified_split_backgrounds(
    catalog: list[BackgroundInfo], val_ratio: float = 0.20, seed: int = 42
) -> tuple[list[BackgroundInfo], list[BackgroundInfo]]:
    """
    Splits background images into train and val stratified by source_name so
    no background textures leak across splits.
    """
    rng = random.Random(seed)
    by_source: dict[str, list[BackgroundInfo]] = defaultdict(list)
    for item in catalog:
        by_source[item.source_name].append(item)

    train_bgs: list[BackgroundInfo] = []
    val_bgs: list[BackgroundInfo] = []
    for src in sorted(by_source.keys()):
        items = list(by_source[src])
        rng.shuffle(items)
        n_val = max(1, int(round(len(items) * val_ratio)))
        val_bgs.extend(items[:n_val])
        train_bgs.extend(items[n_val:])

    return train_bgs, val_bgs


def _allocate_counts(items: list[BackgroundInfo], total_samples: int) -> list[int]:
    """Distributes total_samples as evenly as possible across background items."""
    n = len(items)
    base, rem = divmod(total_samples, n)
    counts = [base + (1 if i < rem else 0) for i in range(n)]
    return counts


class RealisticFlagDatasetGenerator:
    """Generates photorealistic aerial YOLO dataset from real UAV desert crops."""

    def __init__(
        self,
        flags_dir: Path = Path("data/raw_flags"),
        bg_dir: Path = Path(
            "October_Airport_Drone_Dataset/real_images/similar_egyptian_deserts/dataset"
        ),
        metadata_csv: Path = Path(
            "October_Airport_Drone_Dataset/metadata/image_metadata.csv"
        ),
        output_dir: Path = Path("data/orbit_flags_dataset"),
        img_size: int = 1280,
        min_flag_px: int = 45,
        max_flag_px: int = 95,
        seed: int = 42,
    ):
        self.flags_dir = Path(flags_dir)
        self.bg_dir = Path(bg_dir)
        self.metadata_csv = Path(metadata_csv)
        self.output_dir = Path(output_dir)
        self.img_size = img_size
        self.min_flag_px = min_flag_px
        self.max_flag_px = max_flag_px
        self.seed = seed

        self.rng = random.Random(seed)
        self.np_rng = np.random.default_rng(seed)

        self.class_names = list(FLAG_CLASSES)
        self.flag_assets: dict[int, np.ndarray] = {}

    def load_flags(self) -> None:
        """Loads the 4 selected BGRA flag assets."""
        for idx, name in enumerate(self.class_names):
            fpath = self.flags_dir / f"{name}.png"
            if not fpath.exists():
                raise FileNotFoundError(f"Missing required flag asset: {fpath}")
            img = cv2.imread(str(fpath), cv2.IMREAD_UNCHANGED)
            if img is None:
                raise RuntimeError(f"Failed to read flag asset: {fpath}")
            if img.ndim == 2:
                img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
            elif img.shape[2] == 3:
                alpha = np.full(img.shape[:2], 255, dtype=np.uint8)
                img = cv2.merge([img, alpha])
            self.flag_assets[idx] = img
        print(f"[+] Loaded {len(self.flag_assets)} flags: {self.class_names}")

    def _extract_nadir_crop(
        self, bg_bgr: np.ndarray, bg_info: BackgroundInfo
    ) -> tuple[np.ndarray, float]:
        """
        Extracts a square 1280x1280 crop from bg_bgr while keeping GSD realistic
        and avoiding black orthomosaic edge tears. Returns (crop_bgr, effective_gsd).
        """
        h, w = bg_bgr.shape[:2]
        min_dim = min(h, w)

        if min_dim >= self.img_size:
            # Downscale or 1:1 crop from 2560x1920 without upscaling
            crop_s = self.rng.randint(self.img_size, min_dim)
            interp = cv2.INTER_AREA if crop_s > self.img_size else cv2.INTER_LINEAR
        else:
            # 1920x1080 (Al Ghail): 1080x1080 -> 1280x1280 (mild 1.185x)
            crop_s = min_dim
            interp = cv2.INTER_CUBIC

        best_crop = None
        best_black_ratio = 1.0
        for _ in range(12):
            top = self.rng.randint(0, h - crop_s)
            left = self.rng.randint(0, w - crop_s)
            cand = bg_bgr[top : top + crop_s, left : left + crop_s]
            dark_mask = (cand[:, :, 0] < 10) & (cand[:, :, 1] < 10) & (cand[:, :, 2] < 10)
            black_ratio = float(np.count_nonzero(dark_mask)) / float(crop_s * crop_s)
            if black_ratio < best_black_ratio:
                best_black_ratio = black_ratio
                best_crop = cand
            if black_ratio < 0.002:
                break

        crop = cv2.resize(best_crop, (self.img_size, self.img_size), interpolation=interp)

        # Random valid top-down nadir orientation (0/90/180/270 + flips)
        if self.rng.random() < 0.5:
            crop = cv2.flip(crop, 1)
        if self.rng.random() < 0.5:
            crop = cv2.flip(crop, 0)
        rot_k = self.rng.choice([0, 1, 2, 3])
        if rot_k:
            crop = np.rot90(crop, rot_k).copy()

        effective_gsd = bg_info.gsd_cm_px * (crop_s / float(self.img_size))
        return crop, effective_gsd

    def _choose_flag_pixel_width(
        self, bg_info: BackgroundInfo, effective_gsd: float
    ) -> int:
        """
        Chooses target flag length (2m side) in pixels within [45, 95] (50m - 100m AGL)
        while respecting visible terrain scale cues (bushes/structures).
        """
        phys_w = 200.0 / max(effective_gsd, 0.5)
        has_scale_cues = (
            "Ga'ar" in bg_info.source_name
            or "Qantara" in bg_info.source_name
            or "Rujm" in bg_info.source_name
            or bg_info.terrain_category == "desert_roads"
        )
        if bg_info.gsd_cm_px >= 4.0:
            # Al Ghail native ~47 px (~97m AGL)
            lo = self.min_flag_px
            hi = min(self.max_flag_px, int(round(phys_w * 1.22)))
        elif has_scale_cues:
            # Keep close to physical GSD (typically 62-95 px) so bushes/roads stay proportional
            lo = max(self.min_flag_px, int(round(phys_w * 0.72)))
            hi = min(self.max_flag_px, int(round(phys_w * 1.05)))
        else:
            # Open sand/playa/tracks: span full 50m - 100m AGL range (45 - 95 px)
            lo, hi = self.min_flag_px, self.max_flag_px

        if lo > hi:
            lo = max(self.min_flag_px, min(hi, self.max_flag_px))
            hi = self.max_flag_px
        return self.rng.randint(lo, max(lo, hi))

    def _apply_cloth_physics_highres(
        self,
        flag_bgra: np.ndarray,
        sun_angle_rad: float,
        local_ground_bgr: np.ndarray,
    ) -> np.ndarray:
        """
        Renders physical fabric dynamic range, weave, sun-aligned 3D wrinkles,
        organic edge ripple, ground dust, and optional corner anchor stones at 400x200.
        """
        hi_w, hi_h = 400, 200
        src = cv2.resize(flag_bgra, (hi_w, hi_h), interpolation=cv2.INTER_AREA)
        bgr = src[:, :, :3].astype(np.float32)
        alpha = src[:, :, 3].astype(np.float32)

        # 1. Realistic fabric tone compression (no pure 0 black or 255 white)
        black_lift = self.rng.uniform(22.0, 42.0)
        white_cap = self.rng.uniform(216.0, 240.0)
        bgr = black_lift + (bgr / 255.0) * (white_cap - black_lift)

        # Mild dye desaturation so synthetic primary colors look like real cloth
        hsv = cv2.cvtColor(np.clip(bgr, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32)
        hsv[:, :, 1] *= self.rng.uniform(0.76, 0.92)
        bgr = cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR).astype(np.float32)

        # 2. Subtle cloth weave texture
        weave_noise = self.np_rng.normal(1.0, 0.018, (hi_h, hi_w, 1)).astype(np.float32)
        bgr *= weave_noise

        # 3. 3D fabric wrinkles / ripples over uneven sand
        yy, xx = np.mgrid[0:hi_h, 0:hi_w].astype(np.float32)
        kx1 = self.rng.uniform(0.025, 0.065)
        ky1 = self.rng.uniform(-0.04, 0.04)
        ph1 = self.rng.uniform(0, 2 * math.pi)
        kx2 = self.rng.uniform(-0.08, 0.08)
        ky2 = self.rng.uniform(0.04, 0.11)
        ph2 = self.rng.uniform(0, 2 * math.pi)

        low_noise = self.np_rng.normal(0.0, 1.0, (14, 28)).astype(np.float32)
        low_noise = cv2.resize(low_noise, (hi_w, hi_h), interpolation=cv2.INTER_CUBIC)
        height_field = (
            0.50 * np.sin(kx1 * xx + ky1 * yy + ph1)
            + 0.35 * np.sin(kx2 * xx + ky2 * yy + ph2)
            + 0.45 * low_noise
        )
        grad_y, grad_x = np.gradient(height_field)
        sun_dx, sun_dy = math.cos(sun_angle_rad), math.sin(sun_angle_rad)
        shade_dir = grad_x * sun_dx + grad_y * sun_dy
        shade_strength = self.rng.uniform(0.65, 1.45)
        shading = np.clip(1.0 + shade_strength * shade_dir, 0.78, 1.18)[:, :, None]
        bgr *= shading

        # 4. Ground dust / sand film (slightly stronger near borders & fold valleys)
        border_dist = np.minimum(
            np.minimum(xx, hi_w - 1 - xx), np.minimum(yy, hi_h - 1 - yy)
        )
        edge_dust = np.clip(1.0 - border_dist / 36.0, 0.0, 1.0)
        dust_weight = (
            self.rng.uniform(0.04, 0.13)
            + self.rng.uniform(0.04, 0.12) * edge_dust
        )[:, :, None]
        ground_col = local_ground_bgr.reshape(1, 1, 3).astype(np.float32)
        bgr = bgr * (1.0 - dust_weight) + ground_col * dust_weight

        # 5. Optional tiny corner anchor weights (pebbles/sandbags against wind)
        if self.rng.random() < 0.40:
            stone_col = np.clip(ground_col.flatten() * self.rng.uniform(0.55, 0.80), 25, 180)
            corners = [(14, 14), (hi_w - 15, 14), (hi_w - 15, hi_h - 15), (14, hi_h - 15)]
            for cx, cy in corners:
                if self.rng.random() < 0.85:
                    jx = cx + self.rng.randint(-4, 4)
                    jy = cy + self.rng.randint(-4, 4)
                    rad = self.rng.randint(5, 8)
                    cv2.circle(bgr, (jx, jy), rad, stone_col.tolist(), -1, lineType=cv2.LINE_AA)

        # 6. Gentle low-frequency fabric drape along edges (1-2 soft curves, no sawtooth)
        disp_x = self.np_rng.normal(0.0, 1.0, (4, 6)).astype(np.float32)
        disp_y = self.np_rng.normal(0.0, 1.0, (4, 6)).astype(np.float32)
        disp_x = cv2.resize(disp_x, (hi_w, hi_h), interpolation=cv2.INTER_CUBIC) * self.rng.uniform(0.9, 2.1)
        disp_y = cv2.resize(disp_y, (hi_w, hi_h), interpolation=cv2.INTER_CUBIC) * self.rng.uniform(0.9, 2.1)

        pad = 12
        bgr_u8 = np.clip(bgr, 0, 255).astype(np.uint8)
        alpha_u8 = np.clip(alpha, 0, 255).astype(np.uint8)
        # Replicate edge RGB colors into transparent margin to prevent black-edge fringe during warp/resize
        bgr_pad = cv2.copyMakeBorder(bgr_u8, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
        alpha_pad = cv2.copyMakeBorder(alpha_u8, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=0)
        out_pad = cv2.merge([bgr_pad, alpha_pad])
        dx_pad = cv2.copyMakeBorder(disp_x, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
        dy_pad = cv2.copyMakeBorder(disp_y, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
        py, px = np.mgrid[0 : hi_h + 2 * pad, 0 : hi_w + 2 * pad].astype(np.float32)
        warped_bgr = cv2.remap(
            out_pad[:, :, :3],
            px + dx_pad,
            py + dy_pad,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )
        warped_alpha = cv2.remap(
            out_pad[:, :, 3],
            px + dx_pad,
            py + dy_pad,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
        return cv2.merge([warped_bgr, warped_alpha])

    def _project_and_scale_flag(
        self, flag_hi_bgra: np.ndarray, target_w: int
    ) -> tuple[np.ndarray, np.ndarray] | tuple[None, None]:
        """
        Applies random 0-360 yaw rotation and realistic 3D gimbal/ground tilt
        before anti-aliased downscaling to target_w.
        """
        hi_h, hi_w = flag_hi_bgra.shape[:2]

        # 3D rotation: yaw (0-360), small roll/pitch tilt (+/- 11 deg)
        yaw = self.rng.uniform(0, 2 * math.pi)
        pitch = math.radians(self.rng.uniform(-11.0, 11.0))
        roll = math.radians(self.rng.uniform(-11.0, 11.0))

        cy, sy = math.cos(yaw), math.sin(yaw)
        cp, sp = math.cos(pitch), math.sin(pitch)
        cr, sr = math.cos(roll), math.sin(roll)

        Rz = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]], dtype=np.float64)
        Rx = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]], dtype=np.float64)
        Ry = np.array([[cp, 0, sp], [0, 1, 0], [-sp, 0, cp]], dtype=np.float64)
        R = Rx @ Ry @ Rz

        # Project at 2x target scale first, then downsample with INTER_AREA for crisp details
        ss_scale = (target_w * 2.0) / 400.0
        f = 1146.5
        z0 = f / ss_scale
        cx_src, cy_src = hi_w / 2.0, hi_h / 2.0
        src_2d = np.array([[0, 0], [hi_w, 0], [hi_w, hi_h], [0, hi_h]], dtype=np.float32)

        dst_pts = []
        for x, y in src_2d:
            p3 = R @ np.array([x - cx_src, y - cy_src, 0.0])
            zc = p3[2] + z0
            u = f * (p3[0] / zc)
            v = f * (p3[1] / zc)
            dst_pts.append([u, v])
        dst_arr = np.array(dst_pts, dtype=np.float32)

        min_xy = dst_arr.min(axis=0)
        max_xy = dst_arr.max(axis=0)
        margin = 10.0
        dst_arr = dst_arr - min_xy + margin
        ss_w = int(math.ceil(max_xy[0] - min_xy[0] + 2 * margin))
        ss_h = int(math.ceil(max_xy[1] - min_xy[1] + 2 * margin))
        if ss_w < 20 or ss_h < 20 or ss_w > 800 or ss_h > 800:
            return None, None

        H = cv2.getPerspectiveTransform(src_2d, dst_arr)
        warped_rgb_ss = cv2.warpPerspective(
            flag_hi_bgra[:, :, :3],
            H,
            (ss_w, ss_h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REPLICATE,
        )
        warped_a_ss = cv2.warpPerspective(
            flag_hi_bgra[:, :, 3],
            H,
            (ss_w, ss_h),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=0,
        )
        out_w = max(int(round(ss_w / 2.0)), 10)
        out_h = max(int(round(ss_h / 2.0)), 10)
        warped_rgb = cv2.resize(warped_rgb_ss, (out_w, out_h), interpolation=cv2.INTER_AREA)
        warped_a = cv2.resize(warped_a_ss, (out_w, out_h), interpolation=cv2.INTER_AREA)
        warped = cv2.merge([warped_rgb, warped_a])

        alpha = warped[:, :, 3]
        pts = cv2.findNonZero((alpha > 16).astype(np.uint8))
        if pts is None:
            return None, None
        x, y, w, h = cv2.boundingRect(pts)
        if w < 10 or h < 10:
            return None, None

        pad = 2
        x0 = max(0, x - pad)
        y0 = max(0, y - pad)
        x1 = min(out_w, x + w + pad)
        y1 = min(out_h, y + h + pad)
        return warped[y0:y1, x0:x1, :3], warped[y0:y1, x0:x1, 3]

    def _is_clean_roi(self, patch: np.ndarray) -> bool:
        """Avoids placing flags onto black nodata tears or saturated blue vehicles."""
        dark = (patch[:, :, 0] < 12) & (patch[:, :, 1] < 12) & (patch[:, :, 2] < 12)
        if np.count_nonzero(dark) / float(patch.shape[0] * patch.shape[1]) > 0.015:
            return False
        hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
        blue = (hsv[:, :, 0] >= 90) & (hsv[:, :, 0] <= 135) & (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 40)
        if np.count_nonzero(blue) / float(patch.shape[0] * patch.shape[1]) > 0.03:
            return False
        return True

    def _composite_flag_onto_bg(
        self,
        bg: np.ndarray,
        flag_bgr: np.ndarray,
        flag_alpha: np.ndarray,
        pos_x: int,
        pos_y: int,
        sun_angle_rad: float,
    ) -> None:
        """
        Blends flag onto bg in-place with local illumination matching, tight ground
        contact ambient occlusion, sun-aligned edge shadow, optical PSF blur, and sensor noise.
        """
        fh, fw = flag_bgr.shape[:2]
        roi = bg[pos_y : pos_y + fh, pos_x : pos_x + fw]
        roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)

        # 1. Local illumination & color temperature match
        bg_luma = float(roi_gray.mean())
        luma_gain = float(np.clip(0.75 + 0.25 * (bg_luma / 145.0), 0.78, 1.18))
        luma_bias = float(np.clip((bg_luma - 140.0) * 0.14, -18.0, 22.0))

        local_col = np.median(roi.reshape(-1, 3), axis=0).astype(np.float32)
        adj_bgr = flag_bgr.astype(np.float32) * luma_gain + luma_bias
        # Subtle ground ambient bounce light
        adj_bgr = adj_bgr * 0.90 + local_col.reshape(1, 1, 3) * 0.10

        # 2. Optical sharpness match against background ROI
        roi_lap = float(cv2.Laplacian(roi_gray, cv2.CV_64F).var())
        if roi_lap < 70.0:
            sigma = self.rng.uniform(0.60, 0.95)
        elif roi_lap < 180.0:
            sigma = self.rng.uniform(0.35, 0.60)
        else:
            sigma = self.rng.uniform(0.20, 0.42)
        adj_bgr = cv2.GaussianBlur(adj_bgr, (0, 0), sigmaX=sigma, sigmaY=sigma)

        # 3. Sensor noise match
        hp = roi.astype(np.float32) - cv2.GaussianBlur(roi.astype(np.float32), (5, 5), 1.0)
        noise_std = float(np.clip(hp.std() * 0.45, 1.5, 5.5))
        sensor_noise = self.np_rng.normal(0.0, noise_std, adj_bgr.shape).astype(np.float32)
        adj_bgr = np.clip(adj_bgr + sensor_noise, 0, 255)

        # 4. Directional ground shadow along sun vector + very faint contact AO (avoids dark border halo)
        alpha_f = flag_alpha.astype(np.float32) / 255.0
        sh_dist = self.rng.uniform(1.2, 2.8)
        dx_sh = int(round(math.cos(sun_angle_rad) * sh_dist))
        dy_sh = int(round(math.sin(sun_angle_rad) * sh_dist))
        sh_x = int(np.clip(pos_x + dx_sh, 0, self.img_size - fw))
        sh_y = int(np.clip(pos_y + dy_sh, 0, self.img_size - fh))
        sh_blur = cv2.GaussianBlur(alpha_f, (5, 5), 1.2) * self.rng.uniform(0.18, 0.30)
        sh_roi = bg[sh_y : sh_y + fh, sh_x : sh_x + fw].astype(np.float32)
        bg[sh_y : sh_y + fh, sh_x : sh_x + fw] = np.clip(
            sh_roi * (1.0 - sh_blur[:, :, None]), 0, 255
        ).astype(np.uint8)

        # Very subtle underside contact AO (0.04-0.08) so edges meet sand naturally
        ao_mask = cv2.GaussianBlur(alpha_f, (5, 5), 1.0)
        ao_strength = self.rng.uniform(0.04, 0.08)
        roi_after = bg[pos_y : pos_y + fh, pos_x : pos_x + fw].astype(np.float32)
        roi_after *= (1.0 - ao_mask[:, :, None] * ao_strength)

        # 5. Sub-pixel anti-aliased edge feathering + alpha blend
        alpha_blend = cv2.GaussianBlur(alpha_f, (3, 3), 0.45)[:, :, None]
        blended = roi_after * (1.0 - alpha_blend) + adj_bgr * alpha_blend
        bg[pos_y : pos_y + fh, pos_x : pos_x + fw] = np.clip(blended, 0, 255).astype(np.uint8)

    def _apply_whole_frame_augmentations(self, img: np.ndarray) -> np.ndarray:
        """
        Applies coherent whole-image UAV environmental augmentations on ~75% of
        samples while keeping ~25% completely natural (background colors untouched).
        """
        mode = self.rng.choices(
            ["clean_natural", "desert_sun", "cloud_shadow_tint", "flight_dynamics"],
            weights=[0.25, 0.35, 0.20, 0.20],
        )[0]

        if mode == "clean_natural":
            return img

        out = img.astype(np.float32)

        if mode == "desert_sun":
            # Midday sun gamma / contrast + mild warm atmospheric dust veil
            gamma = self.rng.uniform(0.86, 1.16)
            out = 255.0 * np.power(np.clip(out / 255.0, 0.0, 1.0), gamma)
            contrast = self.rng.uniform(0.94, 1.10)
            beta = self.rng.uniform(-10.0, 14.0)
            out = out * contrast + beta
            if self.rng.random() < 0.65:
                dust_col = np.array([150.0, 185.0, 210.0], dtype=np.float32)
                w_dust = self.rng.uniform(0.02, 0.08)
                out = out * (1.0 - w_dust) + dust_col * w_dust

        elif mode == "cloud_shadow_tint":
            # Subtle warm/cool color temperature shift + soft partial cloud shadow
            b_gain = self.rng.uniform(0.93, 1.07)
            g_gain = self.rng.uniform(0.96, 1.04)
            r_gain = self.rng.uniform(0.93, 1.08)
            out[:, :, 0] *= b_gain
            out[:, :, 1] *= g_gain
            out[:, :, 2] *= r_gain

            if self.rng.random() < 0.70:
                yy, xx = np.mgrid[0 : self.img_size, 0 : self.img_size].astype(np.float32)
                ang = self.rng.uniform(0, 2 * math.pi)
                proj = (xx - self.img_size / 2.0) * math.cos(ang) + (yy - self.img_size / 2.0) * math.sin(ang)
                offset = self.rng.uniform(-320.0, 320.0)
                slope = self.rng.uniform(0.004, 0.012)
                shadow_map = 1.0 - (1.0 / (1.0 + np.exp(-(proj - offset) * slope))) * self.rng.uniform(0.10, 0.24)
                out *= shadow_map[:, :, None]

        elif mode == "flight_dynamics":
            # Subtle drone motion blur + ISO grain
            ksize = self.rng.choice([3, 5])
            kernel = np.zeros((ksize, ksize), dtype=np.float32)
            if self.rng.random() < 0.5:
                kernel[ksize // 2, :] = 1.0 / ksize
            else:
                kernel[:, ksize // 2] = 1.0 / ksize
            blurred = cv2.filter2D(out, -1, kernel)
            blend = self.rng.uniform(0.25, 0.60)
            out = out * (1.0 - blend) + blurred * blend

            iso_std = self.rng.uniform(1.5, 4.0)
            out += self.np_rng.normal(0.0, iso_std, out.shape).astype(np.float32)

        return np.clip(out, 0, 255).astype(np.uint8)

    def generate_sample_from_bg(
        self, bg_bgr: np.ndarray, bg_info: BackgroundInfo
    ) -> tuple[np.ndarray, list[tuple[int, float, float, float, float]], dict]:
        """Generates one 1280x1280 image and YOLO labels from a loaded background."""
        canvas, eff_gsd = self._extract_nadir_crop(bg_bgr, bg_info)
        labels: list[tuple[int, float, float, float, float]] = []

        # 8% hard negatives (0 flags) to prevent desert/rock/GCP false positives
        if self.rng.random() < 0.08:
            canvas = self._apply_whole_frame_augmentations(canvas)
            return canvas, labels, {"num_flags": 0, "flag_widths": []}

        # 1 to 4 flags per frame (including full 4-flag Mission 2 scenes)
        num_flags = self.rng.choices([1, 2, 3, 4], weights=[0.25, 0.30, 0.23, 0.22])[0]
        sun_angle_rad = self.rng.uniform(0, 2 * math.pi)

        # Prefer distinct classes when placing 2-4 flags; occasionally allow repeats
        classes_pool = list(self.flag_assets.keys())
        self.rng.shuffle(classes_pool)
        if num_flags > 1 and self.rng.random() < 0.12:
            chosen_classes = [self.rng.choice(classes_pool) for _ in range(num_flags)]
        else:
            chosen_classes = classes_pool[:num_flags]

        occupied_rects: list[tuple[int, int, int, int]] = []
        flag_widths: list[int] = []

        for class_id in chosen_classes:
            target_w = self._choose_flag_pixel_width(bg_info, eff_gsd)
            flag_raw = self.flag_assets[class_id]

            # Trial placement first to sample local ground color and avoid artifacts
            margin_edge = 18
            max_est = int(target_w * 1.35) + 12
            placed = False
            pos_x = pos_y = 0
            for _ in range(40):
                cand_x = self.rng.randint(margin_edge, self.img_size - max_est - margin_edge)
                cand_y = self.rng.randint(margin_edge, self.img_size - max_est - margin_edge)

                # Ensure separation from existing flags
                overlap = False
                for ox, oy, ow, oh in occupied_rects:
                    if not (
                        cand_x + max_est + 22 < ox
                        or cand_x > ox + ow + 22
                        or cand_y + max_est + 22 < oy
                        or cand_y > oy + oh + 22
                    ):
                        overlap = True
                        break
                if overlap:
                    continue

                roi_check = canvas[cand_y : cand_y + max_est, cand_x : cand_x + max_est]
                if self._is_clean_roi(roi_check):
                    pos_x, pos_y = cand_x, cand_y
                    placed = True
                    break

            if not placed:
                continue

            local_roi = canvas[pos_y : pos_y + max_est, pos_x : pos_x + max_est]
            local_ground_bgr = np.median(local_roi.reshape(-1, 3), axis=0).astype(np.uint8)

            flag_hi = self._apply_cloth_physics_highres(flag_raw, sun_angle_rad, local_ground_bgr)
            warped_bgr, warped_alpha = self._project_and_scale_flag(flag_hi, target_w)
            if warped_bgr is None:
                continue

            fh, fw = warped_bgr.shape[:2]
            if pos_x + fw >= self.img_size - 6 or pos_y + fh >= self.img_size - 6:
                continue

            self._composite_flag_onto_bg(
                canvas, warped_bgr, warped_alpha, pos_x, pos_y, sun_angle_rad
            )

            # Tight bounding box strictly over opaque flag pixels (alpha > 24)
            pts = cv2.findNonZero((warped_alpha > 24).astype(np.uint8))
            if pts is None:
                continue
            bx, by, bw, bh = cv2.boundingRect(pts)
            abs_x1 = pos_x + bx
            abs_y1 = pos_y + by
            xc = (abs_x1 + bw / 2.0) / float(self.img_size)
            yc = (abs_y1 + bh / 2.0) / float(self.img_size)
            nw = bw / float(self.img_size)
            nh = bh / float(self.img_size)

            labels.append((class_id, xc, yc, nw, nh))
            occupied_rects.append((abs_x1, abs_y1, bw, bh))
            flag_widths.append(target_w)

        canvas = self._apply_whole_frame_augmentations(canvas)
        return canvas, labels, {"num_flags": len(labels), "flag_widths": flag_widths}

    def generate_dataset(
        self, total_count: int = 1500, val_ratio: float = 0.20
    ) -> dict:
        """Generates the full train/val YOLO dataset and dataset.yaml."""
        self.load_flags()
        catalog = _load_background_catalog(self.bg_dir, self.metadata_csv)
        if not catalog:
            raise FileNotFoundError(f"No background images found in {self.bg_dir}")

        train_bgs, val_bgs = _stratified_split_backgrounds(
            catalog, val_ratio=val_ratio, seed=self.seed
        )
        val_total = int(round(total_count * val_ratio))
        train_total = total_count - val_total

        for split in ("train", "val"):
            (self.output_dir / "images" / split).mkdir(parents=True, exist_ok=True)
            (self.output_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

        print(
            f"[+] Background pool: {len(catalog)} total "
            f"({len(train_bgs)} train BGs -> {train_total} imgs, "
            f"{len(val_bgs)} val BGs -> {val_total} imgs)"
        )

        stats = {
            "train_images": 0,
            "val_images": 0,
            "class_counts": Counter(),
            "flag_count_hist": Counter(),
            "flag_widths": [],
        }

        for split, bgs, target_total in (
            ("val", val_bgs, val_total),
            ("train", train_bgs, train_total),
        ):
            counts = _allocate_counts(bgs, target_total)
            # Randomize output filenames so sample order mixes terrain types
            indices = list(range(target_total))
            self.rng.shuffle(indices)
            idx_ptr = 0

            for bg_info, n_samples in zip(bgs, counts):
                bg_bgr = cv2.imread(str(bg_info.path), cv2.IMREAD_COLOR)
                if bg_bgr is None:
                    raise RuntimeError(f"Failed to read background {bg_info.path}")

                for _ in range(n_samples):
                    sample_idx = indices[idx_ptr]
                    idx_ptr += 1

                    img, labels, meta = self.generate_sample_from_bg(bg_bgr, bg_info)
                    stem = f"orbit_{split}_{sample_idx:06d}"
                    img_path = self.output_dir / "images" / split / f"{stem}.jpg"
                    lbl_path = self.output_dir / "labels" / split / f"{stem}.txt"

                    jpg_q = self.rng.randint(86, 95)
                    cv2.imwrite(
                        str(img_path), img, [int(cv2.IMWRITE_JPEG_QUALITY), jpg_q]
                    )
                    with lbl_path.open("w", encoding="utf-8") as f:
                        for cls_id, xc, yc, nw, nh in labels:
                            f.write(f"{cls_id} {xc:.6f} {yc:.6f} {nw:.6f} {nh:.6f}\n")
                            stats["class_counts"][self.class_names[cls_id]] += 1

                    stats["flag_count_hist"][len(labels)] += 1
                    stats["flag_widths"].extend(meta["flag_widths"])
                    stats[f"{split}_images"] += 1

                    done = stats["train_images"] + stats["val_images"]
                    if done % 150 == 0 or done == total_count:
                        print(f"  -> Generated {done}/{total_count} images...")

        dataset_yaml = {
            "path": str(self.output_dir.resolve()).replace("\\", "/"),
            "train": "images/train",
            "val": "images/val",
            "nc": len(self.class_names),
            "names": {i: name for i, name in enumerate(self.class_names)},
        }
        yaml_path = self.output_dir / "dataset.yaml"
        with yaml_path.open("w", encoding="utf-8") as f:
            yaml.dump(dataset_yaml, f, sort_keys=False)

        print(f"[+] Saved dataset.yaml -> {yaml_path}")
        return stats

    def save_verification_grids(
        self,
        grid_path: Path | None = None,
        closeup_path: Path | None = None,
    ) -> None:
        """Creates a 3x3 overview grid and a zoomed 4x4 flag realism close-up grid."""
        val_imgs = sorted((self.output_dir / "images" / "val").glob("*.jpg"))
        if not val_imgs:
            return

        if grid_path is None:
            grid_path = self.output_dir / "verification_grid.jpg"
        if closeup_path is None:
            closeup_path = self.output_dir / "flag_closeup_grid.jpg"

        colors = [
            (0, 0, 255),    # egypt - red
            (0, 180, 0),    # saudi_arabia - green
            (0, 140, 255),  # uae - orange
            (255, 0, 0),    # kuwait - blue
        ]

        # 1. 3x3 overview grid (resized cells to 640x640 for compact viewing)
        picks = self.rng.sample(val_imgs, min(9, len(val_imgs)))
        cell = 640
        grid = np.zeros((3 * cell, 3 * cell, 3), dtype=np.uint8)
        crop_patches: list[tuple[np.ndarray, str]] = []

        for idx, p in enumerate(picks):
            im = cv2.imread(str(p))
            h, w = im.shape[:2]
            lbl = self.output_dir / "labels" / "val" / f"{p.stem}.txt"
            im_box = im.copy()
            if lbl.exists():
                for line in lbl.read_text(encoding="utf-8").splitlines():
                    parts = line.split()
                    if len(parts) != 5:
                        continue
                    cid = int(parts[0])
                    xc, yc, bw, bh = map(float, parts[1:])
                    x1 = int((xc - bw / 2) * w)
                    y1 = int((yc - bh / 2) * h)
                    x2 = int((xc + bw / 2) * w)
                    y2 = int((yc + bh / 2) * h)
                    cv2.rectangle(im_box, (x1, y1), (x2, y2), colors[cid % 4], 3)
                    cv2.putText(
                        im_box,
                        self.class_names[cid],
                        (x1, max(y1 - 8, 22)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        colors[cid % 4],
                        2,
                    )
                    # Save clean zoom-in patch without bbox overlay
                    pad = 55
                    cx1 = max(0, x1 - pad)
                    cy1 = max(0, y1 - pad)
                    cx2 = min(w, x2 + pad)
                    cy2 = min(h, y2 + pad)
                    patch = im[cy1:cy2, cx1:cx2]
                    if patch.size > 0 and len(crop_patches) < 16:
                        crop_patches.append((patch, f"{self.class_names[cid]} ({x2-x1}x{y2-y1}px)"))

            r, c = divmod(idx, 3)
            grid[r * cell : (r + 1) * cell, c * cell : (c + 1) * cell] = cv2.resize(
                im_box, (cell, cell), interpolation=cv2.INTER_AREA
            )

        cv2.imwrite(str(grid_path), grid, [int(cv2.IMWRITE_JPEG_QUALITY), 92])

        # 2. Zoomed 4x4 close-up grid (without bounding boxes so user inspects realism!)
        if len(crop_patches) < 16:
            for p in val_imgs:
                if len(crop_patches) >= 16:
                    break
                im = cv2.imread(str(p))
                h, w = im.shape[:2]
                lbl = self.output_dir / "labels" / "val" / f"{p.stem}.txt"
                if not lbl.exists():
                    continue
                for line in lbl.read_text(encoding="utf-8").splitlines():
                    parts = line.split()
                    if len(parts) != 5:
                        continue
                    cid = int(parts[0])
                    xc, yc, bw, bh = map(float, parts[1:])
                    x1 = int((xc - bw / 2) * w)
                    y1 = int((yc - bh / 2) * h)
                    x2 = int((xc + bw / 2) * w)
                    y2 = int((yc + bh / 2) * h)
                    pad = 55
                    patch = im[max(0, y1 - pad) : min(h, y2 + pad), max(0, x1 - pad) : min(w, x2 + pad)]
                    if patch.size > 0:
                        crop_patches.append((patch, f"{self.class_names[cid]} ({x2-x1}x{y2-y1}px)"))
                    if len(crop_patches) >= 16:
                        break

        c_cell = 320
        c_grid = np.zeros((4 * c_cell, 4 * c_cell, 3), dtype=np.uint8)
        for idx, (patch, label_txt) in enumerate(crop_patches[:16]):
            r, c = divmod(idx, 4)
            ph, pw = patch.shape[:2]
            scale = min(c_cell / pw, c_cell / ph)
            nw, nh = int(pw * scale), int(ph * scale)
            rs = cv2.resize(patch, (nw, nh), interpolation=cv2.INTER_CUBIC)
            tile = np.zeros((c_cell, c_cell, 3), dtype=np.uint8)
            oy = (c_cell - nh) // 2
            ox = (c_cell - nw) // 2
            tile[oy : oy + nh, ox : ox + nw] = rs
            cv2.putText(tile, label_txt, (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            c_grid[r * c_cell : (r + 1) * c_cell, c * c_cell : (c + 1) * c_cell] = tile

        cv2.imwrite(str(closeup_path), c_grid, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        print(f"[+] Saved grids -> {grid_path}, {closeup_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="ORBIT Realistic Aerial Flag Dataset Generator")
    parser.add_argument("--flags-dir", type=Path, default=Path("data/raw_flags"))
    parser.add_argument(
        "--bg-dir",
        type=Path,
        default=Path("October_Airport_Drone_Dataset/real_images/similar_egyptian_deserts/dataset"),
    )
    parser.add_argument(
        "--metadata-csv",
        type=Path,
        default=Path("October_Airport_Drone_Dataset/metadata/image_metadata.csv"),
    )
    parser.add_argument("--output-dir", type=Path, default=Path("data/orbit_flags_dataset"))
    parser.add_argument("--count", type=int, default=1500)
    parser.add_argument("--img-size", type=int, default=1280)
    parser.add_argument("--min-flag-px", type=int, default=45)
    parser.add_argument("--max-flag-px", type=int, default=95)
    parser.add_argument("--val-ratio", type=float, default=0.20)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    gen = RealisticFlagDatasetGenerator(
        flags_dir=args.flags_dir,
        bg_dir=args.bg_dir,
        metadata_csv=args.metadata_csv,
        output_dir=args.output_dir,
        img_size=args.img_size,
        min_flag_px=args.min_flag_px,
        max_flag_px=args.max_flag_px,
        seed=args.seed,
    )
    stats = gen.generate_dataset(total_count=args.count, val_ratio=args.val_ratio)
    gen.save_verification_grids()
    print("\n=== Dataset Generation Summary ===")
    print(f"Train images: {stats['train_images']}, Val images: {stats['val_images']}")
    print(f"Class counts: {dict(stats['class_counts'])}")
    print(f"Flags/image distribution: {dict(sorted(stats['flag_count_hist'].items()))}")
    if stats["flag_widths"]:
        arr = np.array(stats["flag_widths"])
        print(f"Flag width px: min={arr.min()}, median={int(np.median(arr))}, max={arr.max()}")


if __name__ == "__main__":
    main()
