import os
import glob
import random
import argparse
from pathlib import Path
import numpy as np
import cv2
import yaml


class SyntheticDatasetGenerator:
    """
    Generates synthetic aerial drone datasets for flag reconnaissance missions.
    Strictly follows ICMTC 2026 Multi-Rotors Challenge Rulebook specifications:
    - Target flag size: 2.0m x 1.0m (2:1 aspect ratio, Rulebook Annex C.2).
    - Drone flight height: 50m - 100m AGL (simulated GSD).
    - Terrain: Egyptian desert sand, gravel, airfield tarmac & runway transitions (October Airport).
    - Photorealistic augmentations: desert glare, dust tint, vibration blur, edge feathering, contact shadows.
    """

    def __init__(
        self,
        flags_dir: str = "data/raw_flags",
        backgrounds_dir: str = "data/raw_backgrounds",
        output_dir: str = "data/synthetic_dataset",
        img_size: int = 640,
        min_flag_width: int = 35,
        max_flag_width: int = 105,
        val_ratio: float = 0.2,
        seed: int = 42,
    ):
        self.flags_dir = Path(flags_dir)
        self.backgrounds_dir = Path(backgrounds_dir)
        self.output_dir = Path(output_dir)
        self.img_size = img_size
        self.min_flag_width = min_flag_width
        self.max_flag_width = max_flag_width
        self.val_ratio = val_ratio
        random.seed(seed)
        np.random.seed(seed)

        self.class_names = []
        self.flag_images = {}
        self.background_files = []

    def load_assets(self):
        """Loads all transparent flag PNGs and background image paths."""
        flag_files = sorted(
            list(self.flags_dir.glob("*.png")) + list(self.flags_dir.glob("*.jpg"))
        )
        if not flag_files:
            raise FileNotFoundError(f"No flag images found in {self.flags_dir}")

        self.class_names = [f.stem for f in flag_files]
        for idx, fpath in enumerate(flag_files):
            img = cv2.imread(str(fpath), cv2.IMREAD_UNCHANGED)
            if img is None:
                continue
            # Ensure 4-channel BGRA
            if len(img.shape) == 2:
                img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
            elif img.shape[2] == 3:
                alpha = np.full((img.shape[0], img.shape[1]), 255, dtype=np.uint8)
                img = cv2.merge([img, alpha])
            self.flag_images[idx] = img

        # Find background files
        self.background_files = (
            list(self.backgrounds_dir.glob("*.jpg"))
            + list(self.backgrounds_dir.glob("*.png"))
            + list(self.backgrounds_dir.glob("*.jpeg"))
        )
        if not self.background_files:
            raise FileNotFoundError(f"No background images found in {self.backgrounds_dir}")

        print(f"[+] Loaded {len(self.flag_images)} flag classes: {self.class_names}")
        print(f"[+] Loaded {len(self.background_files)} desert background assets.")

    def get_random_background_crop(self) -> np.ndarray:
        """Loads a random background and crops a patch of size (img_size, img_size)."""
        bg_path = random.choice(self.background_files)
        bg_img = cv2.imread(str(bg_path))
        if bg_img is None:
            # Fallback to plain desert color if load fails
            return np.full((self.img_size, self.img_size, 3), (150, 195, 225), dtype=np.uint8)

        h, w = bg_img.shape[:2]
        if h < self.img_size or w < self.img_size:
            scale = max(self.img_size / float(w), self.img_size / float(h))
            new_w, new_h = int(w * scale) + 10, int(h * scale) + 10
            bg_img = cv2.resize(bg_img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
            h, w = bg_img.shape[:2]

        top = random.randint(0, h - self.img_size)
        left = random.randint(0, w - self.img_size)
        crop = bg_img[top : top + self.img_size, left : left + self.img_size].copy()

        # Random horizontal / vertical flips & 90-degree rotations
        if random.random() > 0.5:
            crop = cv2.flip(crop, 1)
        if random.random() > 0.5:
            crop = cv2.flip(crop, 0)
        rot_k = random.choice([0, 1, 2, 3])
        if rot_k > 0:
            crop = np.rot90(crop, rot_k).copy()

        return crop

    def transform_flag(
        self, flag_bgra: np.ndarray, target_w: int
    ) -> tuple[np.ndarray, np.ndarray, tuple[int, int]]:
        """
        Resizes, rotates (0-360 deg), and applies perspective tilt (simulating drone tilt/banking).
        Returns transformed BGR image, alpha mask, and (width, height).
        """
        # Exact 2:1 ratio per rulebook Annex C.2
        target_h = max(int(target_w * 0.5), 10)
        resized = cv2.resize(flag_bgra, (target_w, target_h), interpolation=cv2.INTER_AREA)

        # 1. Random Rotation (0 to 360 degrees)
        angle = random.uniform(0, 360)
        diagonal = int(np.ceil(np.sqrt(target_w**2 + target_h**2)))
        pad_x = (diagonal - target_w) // 2
        pad_y = (diagonal - target_h) // 2

        padded = cv2.copyMakeBorder(
            resized, pad_y, pad_y, pad_x, pad_x, cv2.BORDER_CONSTANT, value=[0, 0, 0, 0]
        )

        center = (padded.shape[1] // 2, padded.shape[0] // 2)
        rot_mat = cv2.getRotationMatrix2D(center, angle, 1.0)
        rotated = cv2.warpAffine(
            padded,
            rot_mat,
            (padded.shape[1], padded.shape[0]),
            flags=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=[0, 0, 0, 0],
        )

        # 2. Perspective Tilt (simulating drone tilt up to +/- 15 deg)
        if random.random() > 0.25:
            rh, rw = rotated.shape[:2]
            src_pts = np.float32([[0, 0], [rw, 0], [rw, rh], [0, rh]])
            tilt_max = max(int(min(rw, rh) * 0.12), 4)
            dx1, dy1 = random.randint(-tilt_max, tilt_max), random.randint(-tilt_max, tilt_max)
            dx2, dy2 = random.randint(-tilt_max, tilt_max), random.randint(-tilt_max, tilt_max)
            dst_pts = np.float32(
                [
                    [dx1, dy1],
                    [rw + dx2, dy1],
                    [rw + dx2, rh + dy2],
                    [dx1, rh + dy2],
                ]
            )
            warp_mat = cv2.getPerspectiveTransform(src_pts, dst_pts)
            rotated = cv2.warpPerspective(
                rotated,
                warp_mat,
                (rw, rh),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT,
                borderValue=[0, 0, 0, 0],
            )

        # Extract Alpha and BGR
        bgr = rotated[:, :, :3]
        alpha = rotated[:, :, 3]

        # Find tight bounding box of alpha non-zero pixels
        pts = cv2.findNonZero(alpha)
        if pts is None:
            return None, None, None

        x, y, w, h = cv2.boundingRect(pts)
        if w < 5 or h < 5:
            return None, None, None

        cropped_bgr = bgr[y : y + h, x : x + w]
        cropped_alpha = alpha[y : y + h, x : x + w]

        return cropped_bgr, cropped_alpha, (w, h)

    def apply_photorealistic_effects(
        self, flag_bgr: np.ndarray, alpha_mask: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        """Applies realistic lighting, desert glare, dust tint, vibration blur, and edge feathering."""
        # 1. Edge Feathering
        alpha_float = alpha_mask.astype(np.float32) / 255.0
        alpha_blurred = cv2.GaussianBlur(alpha_float, (3, 3), 0)

        # 2. Lighting & Midday Sun Exposure
        brightness = random.uniform(0.85, 1.25)
        contrast = random.uniform(0.90, 1.15)
        bgr_adj = cv2.convertScaleAbs(flag_bgr, alpha=contrast, beta=(brightness - 1.0) * 45)

        # 3. Desert Dust / Color Tint (fine warm sandy tint)
        if random.random() > 0.35:
            sandy_tint = np.array([25, 50, 70], dtype=np.uint8)  # BGR warm desert dust
            blend_factor = random.uniform(0.04, 0.16)
            bgr_adj = cv2.addWeighted(
                bgr_adj, 1.0 - blend_factor, np.full_like(bgr_adj, sandy_tint), blend_factor, 0
            )

        # 4. Slight Drone Motor Vibration / Motion Blur
        if random.random() > 0.5:
            ksize = random.choice([3, 5])
            kernel = np.zeros((ksize, ksize))
            if random.random() > 0.5:
                kernel[int((ksize - 1) / 2), :] = np.ones(ksize)
            else:
                kernel[:, int((ksize - 1) / 2)] = np.ones(ksize)
            kernel /= ksize
            bgr_adj = cv2.filter2D(bgr_adj, -1, kernel)

        return bgr_adj, alpha_blurred

    def generate_single_sample(self) -> tuple[np.ndarray, list[tuple[int, float, float, float, float]]]:
        """
        Creates one composite image with 1 to 4 flags (or 0 for hard negative).
        Returns composite BGR image and list of YOLO labels: (class_id, x_center, y_center, width, height).
        """
        bg = self.get_random_background_crop()
        labels = []

        # 10% chance of hard negative (no flags in frame)
        if random.random() < 0.10:
            return bg, labels

        # Rulebook mentions 4 flags placed in search area
        num_flags = random.choices([1, 2, 3, 4], weights=[0.40, 0.35, 0.18, 0.07])[0]
        occupied_rects = []

        # Try to balance flag classes
        available_classes = list(self.flag_images.keys())
        random.shuffle(available_classes)

        for i in range(num_flags):
            class_id = available_classes[i % len(available_classes)]
            flag_raw = self.flag_images[class_id]

            # Scale corresponding to 50m - 100m AGL
            target_w = random.randint(self.min_flag_width, self.max_flag_width)

            trans_bgr, trans_alpha, dims = self.transform_flag(flag_raw, target_w)
            if trans_bgr is None:
                continue

            fw, fh = dims
            if fw >= self.img_size - 15 or fh >= self.img_size - 15:
                continue

            # Find non-overlapping position
            placed = False
            for _ in range(30):
                pos_x = random.randint(8, self.img_size - fw - 8)
                pos_y = random.randint(8, self.img_size - fh - 8)

                overlap = False
                for ox, oy, ow, oh in occupied_rects:
                    # Minimum margin of 10 pixels between flags
                    if not (
                        pos_x + fw + 10 < ox
                        or pos_x > ox + ow + 10
                        or pos_y + fh + 10 < oy
                        or pos_y > oy + oh + 10
                    ):
                        overlap = True
                        break

                if not overlap:
                    placed = True
                    break

            if not placed:
                continue

            # Contact shadow on ground (subtle dark border underneath flag)
            shadow_mask = cv2.GaussianBlur((trans_alpha * 255).astype(np.uint8), (7, 7), 0)
            sh_x = min(pos_x + random.randint(1, 3), self.img_size - fw)
            sh_y = min(pos_y + random.randint(1, 4), self.img_size - fh)
            shadow_roi = bg[sh_y : sh_y + fh, sh_x : sh_x + fw].astype(np.float32)
            shadow_alpha = (shadow_mask.astype(np.float32) / 255.0) * 0.28
            shadow_alpha_3 = np.dstack([shadow_alpha, shadow_alpha, shadow_alpha])
            bg[sh_y : sh_y + fh, sh_x : sh_x + fw] = np.clip(
                shadow_roi * (1.0 - shadow_alpha_3), 0, 255
            ).astype(np.uint8)

            # Apply realistic photometric effects & edge feathering
            flag_fx, alpha_fx = self.apply_photorealistic_effects(trans_bgr, trans_alpha)

            # Alpha blend flag onto background
            roi = bg[pos_y : pos_y + fh, pos_x : pos_x + fw].astype(np.float32)
            alpha_3ch = np.dstack([alpha_fx, alpha_fx, alpha_fx])
            flag_float = flag_fx.astype(np.float32)

            blended = roi * (1.0 - alpha_3ch) + flag_float * alpha_3ch
            bg[pos_y : pos_y + fh, pos_x : pos_x + fw] = np.clip(blended, 0, 255).astype(np.uint8)

            occupied_rects.append((pos_x, pos_y, fw, fh))

            # YOLO coordinates: (class_id, x_center, y_center, width, height) normalized to [0, 1]
            x_center = (pos_x + fw / 2.0) / self.img_size
            y_center = (pos_y + fh / 2.0) / self.img_size
            norm_w = fw / float(self.img_size)
            norm_h = fh / float(self.img_size)

            labels.append((class_id, x_center, y_center, norm_w, norm_h))

        return bg, labels

    def generate(self, total_count: int = 1000):
        """Runs batch generation and outputs dataset structure ready for YOLO training."""
        self.load_assets()

        # Prepare directory structure
        for split in ["train", "val"]:
            (self.output_dir / "images" / split).mkdir(parents=True, exist_ok=True)
            (self.output_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

        print(f"\n[*] Generating {total_count} synthetic samples ({int(total_count * (1 - self.val_ratio))} train, {int(total_count * self.val_ratio)} val)...")
        val_count = int(total_count * self.val_ratio)

        for i in range(total_count):
            split = "val" if i < val_count else "train"
            img, labels = self.generate_single_sample()

            base_name = f"synth_{split}_{i:06d}"
            img_path = self.output_dir / "images" / split / f"{base_name}.jpg"
            lbl_path = self.output_dir / "labels" / split / f"{base_name}.txt"

            cv2.imwrite(str(img_path), img, [int(cv2.IMWRITE_JPEG_QUALITY), 95])

            with open(lbl_path, "w", encoding="utf-8") as f:
                for l in labels:
                    f.write(f"{l[0]} {l[1]:.6f} {l[2]:.6f} {l[3]:.6f} {l[4]:.6f}\n")

            if (i + 1) % 100 == 0 or (i + 1) == total_count:
                print(f"  -> Generated {i + 1}/{total_count} samples ({split})")

        # Create dataset.yaml for YOLO training
        dataset_yaml = {
            "path": os.path.abspath(str(self.output_dir)).replace("\\", "/"),
            "train": "images/train",
            "val": "images/val",
            "nc": len(self.class_names),
            "names": {i: name for i, name in enumerate(self.class_names)},
        }

        yaml_path = self.output_dir / "dataset.yaml"
        with open(yaml_path, "w", encoding="utf-8") as f:
            yaml.dump(dataset_yaml, f, sort_keys=False)

        print(f"\n[✔] Dataset Generation Complete!")
        print(f"[✔] Dataset config created at: {yaml_path}")
        print(f"[✔] Total classes: {len(self.class_names)} -> {self.class_names}")

    def generate_verification_grid(self, output_path: str = "data/dataset_verification_grid.jpg", grid_size: tuple[int, int] = (3, 3)):
        """Draws bounding boxes and class names on a grid of sample validation images for visual inspection."""
        val_images = list((self.output_dir / "images" / "val").glob("*.jpg"))
        if not val_images:
            return

        cols, rows = grid_size
        total_cells = cols * rows
        samples = random.sample(val_images, min(total_cells, len(val_images)))

        cell_w, cell_h = self.img_size, self.img_size
        grid_img = np.zeros((rows * cell_h, cols * cell_w, 3), dtype=np.uint8)

        color_map = [
            (0, 0, 255),    # Red
            (0, 255, 0),    # Green
            (255, 0, 0),    # Blue
            (0, 255, 255),  # Yellow
            (255, 0, 255),  # Magenta
            (0, 165, 255),  # Orange
        ]

        for idx, img_file in enumerate(samples):
            r = idx // cols
            c = idx % cols
            img = cv2.imread(str(img_file))
            lbl_file = self.output_dir / "labels" / "val" / f"{img_file.stem}.txt"

            if lbl_file.exists():
                with open(lbl_file, "r") as f:
                    for line in f:
                        parts = line.strip().split()
                        if len(parts) == 5:
                            cls_id = int(parts[0])
                            xc, yc, w, h = map(float, parts[1:])
                            x1 = int((xc - w / 2.0) * cell_w)
                            y1 = int((yc - h / 2.0) * cell_h)
                            x2 = int((xc + w / 2.0) * cell_w)
                            y2 = int((yc + h / 2.0) * cell_h)

                            color = color_map[cls_id % len(color_map)]
                            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
                            label_str = self.class_names[cls_id] if cls_id < len(self.class_names) else str(cls_id)
                            cv2.putText(
                                img, label_str, (x1, max(y1 - 5, 15)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2
                            )

            grid_img[r * cell_h : (r + 1) * cell_h, c * cell_w : (c + 1) * cell_w] = img

        cv2.imwrite(output_path, grid_img, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        print(f"[✔] Visual verification grid saved at: {output_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ORBIT UAV Synthetic Dataset Generator")
    parser.add_argument("--flags-dir", type=str, default="data/raw_flags")
    parser.add_argument("--bg-dir", type=str, default="data/raw_backgrounds")
    parser.add_argument("--output-dir", type=str, default="data/synthetic_dataset")
    parser.add_argument("--count", type=int, default=1000, help="Number of images to generate")
    parser.add_argument("--img-size", type=int, default=640)

    args = parser.parse_args()

    generator = SyntheticDatasetGenerator(
        flags_dir=args.flags_dir,
        backgrounds_dir=args.bg_dir,
        output_dir=args.output_dir,
        img_size=args.img_size,
    )
    generator.generate(total_count=args.count)
    generator.generate_verification_grid()
