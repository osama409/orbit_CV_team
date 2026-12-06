"""
ORBIT UAV Team - Presentation Generator for ICMTC 2026
Builds a visually striking, professional 16:9 widescreen PowerPoint presentation (.pptx)
with custom dark aerospace styling, component photos, structured cards, and embedded Arabic speaker notes.
"""

import sys
from pathlib import Path
import pptx
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# --- Color Palette (Dark Aerospace Theme) ---
BG_DARK = RGBColor(11, 15, 25)         # Deep slate/black (#0B0F19)
CARD_BG = RGBColor(22, 32, 50)         # Dark navy container (#162032)
CARD_BG_LIGHT = RGBColor(30, 41, 59)   # Slightly lighter slate (#1E293B)
CARD_BORDER = RGBColor(51, 65, 85)     # Subtle border (#334155)

ACCENT_CYAN = RGBColor(0, 210, 255)    # Electric Cyan (#00D2FF)
ACCENT_BLUE = RGBColor(56, 189, 248)   # Sky Blue (#38BDF8)
ACCENT_AMBER = RGBColor(245, 158, 11)  # Warm Amber (#F59E0B)
ACCENT_GREEN = RGBColor(16, 185, 129)  # Emerald (#10B981)
ACCENT_PURPLE = RGBColor(168, 85, 247) # Vibrant Purple (#A855F7)
ACCENT_RED = RGBColor(239, 68, 68)     # Coral Red (#EF4444)

TEXT_WHITE = RGBColor(255, 255, 255)
TEXT_MUTED = RGBColor(148, 163, 184)   # Slate 400
TEXT_LIGHT = RGBColor(226, 232, 240)   # Slate 200

PROJECT_DIR = Path("d:/AI_Workflow/orbit drone")
DATA_DIR = PROJECT_DIR / "data"


def create_deck():
    prs = pptx.Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    def set_bg(slide):
        bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(13.333), Inches(7.5))
        bg.fill.solid()
        bg.fill.fore_color.rgb = BG_DARK
        bg.line.fill.background()
        return bg

    def add_header(slide, title, category="ORBIT UAV • COMPUTER VISION & AI", has_logo=True):
        # Category / Tracker
        cat_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(10), Inches(0.4))
        tf_c = cat_box.text_frame
        tf_c.word_wrap = True
        p_c = tf_c.paragraphs[0]
        p_c.text = category.upper()
        p_c.font.size = Pt(11)
        p_c.font.bold = True
        p_c.font.color.rgb = ACCENT_CYAN
        p_c.font.name = "Segoe UI"

        # Main Title
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.7), Inches(10), Inches(0.7))
        tf_t = title_box.text_frame
        tf_t.word_wrap = True
        p_t = tf_t.paragraphs[0]
        p_t.text = title
        p_t.font.size = Pt(24)
        p_t.font.bold = True
        p_t.font.color.rgb = TEXT_WHITE
        p_t.font.name = "Segoe UI"

        # Subtle divider line
        line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(1.45), Inches(11.733), Inches(0.02))
        line.fill.solid()
        line.fill.fore_color.rgb = CARD_BORDER
        line.line.fill.background()

        # Logo at top right if exists
        logo_path = DATA_DIR / "orbit_logo.png"
        if has_logo and logo_path.exists():
            slide.shapes.add_picture(str(logo_path), Inches(11.2), Inches(0.4), width=Inches(1.3))

    def add_card(slide, left, top, width, height, bg=CARD_BG, border=CARD_BORDER, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
        card = slide.shapes.add_shape(shape, Inches(left), Inches(top), Inches(width), Inches(height))
        card.fill.solid()
        card.fill.fore_color.rgb = bg
        if border:
            card.line.color.rgb = border
            card.line.width = Pt(1.2)
        else:
            card.line.fill.background()
        return card

    def add_badge(slide, left, top, text, bg_color=ACCENT_CYAN, text_color=BG_DARK, font_size=10, width=1.5, height=0.3):
        badge = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
        badge.fill.solid()
        badge.fill.fore_color.rgb = bg_color
        badge.line.fill.background()
        tf = badge.text_frame
        tf.word_wrap = False
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]
        p.text = text
        p.alignment = PP_ALIGN.CENTER
        p.font.size = Pt(font_size)
        p.font.bold = True
        p.font.color.rgb = text_color
        p.font.name = "Segoe UI"
        return badge

    def set_notes(slide, notes_text):
        slide.notes_slide.notes_text_frame.text = notes_text

    # ==========================================
    # SLIDE 1: Title & Cover Slide
    # ==========================================
    s1 = prs.slides.add_slide(blank_layout)
    set_bg(s1)

    # Accent decorative glow
    glow = s1.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.2), Inches(11.733), Inches(5.1))
    glow.fill.solid()
    glow.fill.fore_color.rgb = CARD_BG
    glow.line.color.rgb = CARD_BORDER
    glow.line.width = Pt(1.5)

    # ORBIT Logo centered inside card
    logo_path = DATA_DIR / "orbit_logo.png"
    if logo_path.exists():
        s1.shapes.add_picture(str(logo_path), Inches(1.3), Inches(1.6), width=Inches(1.8))

    add_badge(s1, 1.3, 2.6, "ICMTC 2026 | MULTI-ROTORS CHALLENGE UAVC-9", bg_color=ACCENT_CYAN, text_color=BG_DARK, width=4.5, height=0.38)

    # Title
    t_box = s1.shapes.add_textbox(Inches(1.3), Inches(3.2), Inches(10.5), Inches(1.6))
    tf = t_box.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.text = "Computer Vision & Mission AI Strategy"
    p1.font.size = Pt(36)
    p1.font.bold = True
    p1.font.color.rgb = TEXT_WHITE
    p1.font.name = "Segoe UI"

    p2 = tf.add_paragraph()
    p2.text = "From Aerial Pixels to Target Geo-referencing & Precision Autonomous Airdrop"
    p2.font.size = Pt(18)
    p2.font.color.rgb = ACCENT_BLUE
    p2.font.name = "Segoe UI"

    # Metadata cards inside cover
    meta_data = [
        ("Sub-team Size", "7 Members (AI & CV)", ACCENT_CYAN),
        ("Target Flight Alt", "50m - 100m AGL", ACCENT_AMBER),
        ("Key Mission", "Mission 2 (Recon & Drop)", ACCENT_GREEN),
        ("Hardware Stack", "Siyi 4K + Pi 5 + Ubiquiti", ACCENT_PURPLE),
    ]
    for i, (label, val, col) in enumerate(meta_data):
        bx = 1.3 + (i * 2.7)
        c = add_card(s1, bx, 5.0, 2.5, 0.9, bg=CARD_BG_LIGHT, border=CARD_BORDER)
        tbox = s1.shapes.add_textbox(Inches(bx + 0.1), Inches(5.05), Inches(2.3), Inches(0.8))
        tf = tbox.text_frame
        p = tf.paragraphs[0]
        p.text = label.upper()
        p.font.size = Pt(9)
        p.font.bold = True
        p.font.color.rgb = col
        p.font.name = "Segoe UI"
        p_val = tf.add_paragraph()
        p_val.text = val
        p_val.font.size = Pt(12)
        p_val.font.bold = True
        p_val.font.color.rgb = TEXT_WHITE
        p_val.font.name = "Segoe UI"

    set_notes(s1, """يا شباب، أهلاً بكم في ضربة البداية الرسمية لتيم الـ CV & AI لمشروع ORBIT ومسابقة الكلية الفنية العسكرية ICMTC 2026.
إحنا أكبر تيم في المشروع بالكامل (7 أفراد)، وده لأن نجاح الطائرة في Mission 2 متوقف 100% على الكود والذكاء الاصطناعي اللي هنعمله.
النهاردة هنوضح: إيه المطلوب منا بالظبط، مواصفات الداتاسيت اللي هنشتغل عليها، خطتنا للأسبوع ده، والأهم: إزاي هننظم شغلنا مع بعض.""")

    # ==========================================
    # SLIDE 2: The Big Picture & Scoring Stakes
    # ==========================================
    s2 = prs.slides.add_slide(blank_layout)
    set_bg(s2)
    add_header(s2, "The Big Picture: Competition Structure & CV Scoring Stakes")

    # 3 Big Stat Cards
    stats = [
        ("600 POINTS", "TOTAL COMPETITION SCORE", "Design (100) + Flight Readiness (150) + Demonstration Flights (350-400)", ACCENT_CYAN),
        ("200 POINTS", "MISSION 2: RECON & AIRDROP", "The ultimate challenge: search area, locate flags, and drop ground vehicle", ACCENT_AMBER),
        ("135+ POINTS", "DIRECT CV INFLUENCE", "80 Pts (Flags ID & GPS) + 30 Pts (Airdrop Accuracy) + 20 Pts (Autonomy)", ACCENT_GREEN),
    ]
    for i, (big, title, desc, col) in enumerate(stats):
        cx = 0.8 + (i * 4.0)
        add_card(s2, cx, 1.8, 3.733, 2.6, bg=CARD_BG, border=CARD_BORDER)
        # Big Stat
        sbox = s2.shapes.add_textbox(Inches(cx + 0.2), Inches(2.0), Inches(3.3), Inches(0.9))
        tf = sbox.text_frame
        p = tf.paragraphs[0]
        p.text = big
        p.font.size = Pt(32)
        p.font.bold = True
        p.font.color.rgb = col
        p.font.name = "Segoe UI"

        p_t = tf.add_paragraph()
        p_t.text = title
        p_t.font.size = Pt(11)
        p_t.font.bold = True
        p_t.font.color.rgb = TEXT_WHITE
        p_t.font.name = "Segoe UI"

        p_d = tf.add_paragraph()
        p_d.text = desc
        p_d.font.size = Pt(11)
        p_d.font.color.rgb = TEXT_MUTED
        p_d.font.name = "Segoe UI"

    # Mission 2 Scoring Breakdown table card
    add_card(s2, 0.8, 4.7, 11.733, 2.1, bg=CARD_BG_LIGHT, border=CARD_BORDER)
    m2_box = s2.shapes.add_textbox(Inches(1.1), Inches(4.8), Inches(11.1), Inches(1.9))
    tf2 = m2_box.text_frame
    p_hdr = tf2.paragraphs[0]
    p_hdr.text = "WHY CV IS THE MVP IN MISSION 2:"
    p_hdr.font.size = Pt(13)
    p_hdr.font.bold = True
    p_hdr.font.color.rgb = ACCENT_CYAN
    p_hdr.font.name = "Segoe UI"

    points_list = [
        "• Flags Identification (40 Pts): 10 points for each correctly identified flag among the 4 scattered targets.",
        "• Flags GPS Geo-referencing (40 Pts): 10 points per flag for GPS accuracy (< 20m error = Full 10 pts; diminishes up to 60m).",
        "• Precision Payload Drop (25-30 Pts): Delivering ground vehicle within 5m of target flag gives maximum score.",
        "• Autonomous Operations (20 Pts): Complete automatic search, lock, delivery and landing without manual RC intervention."
    ]
    for pt in points_list:
        p = tf2.add_paragraph()
        p.text = pt
        p.font.size = Pt(11)
        p.font.color.rgb = TEXT_LIGHT
        p.font.name = "Segoe UI"

    set_notes(s2, """عشان نعرف حجم المسؤولية اللي علينا، المسابقة كلها من 600 نقطة. المهمة الثانية لوحدها عليها 200 نقطة.
الحكام حاطين 80 نقطة صريحة ومباشرة على شغلنا: 10 نقاط لكل علم نكتشفه صح، و10 نقاط لدقة إحداثيات الـ GPS بتاعته (4 أعلام = 80 نقطة).
غير كده، الطيارة مش هتعرف تسقط الشحنة في دايرة أقل من 5 متر (اللي عليها 30 نقطة) إلا لو إحنا حسبنا إحداثي الهدف بالمللي وسلمناه للطيار الآلي.
يعني إحنا متحكمين في أكتر من 65% من درجات المهمة دي!""")

    # ==========================================
    # SLIDE 3: The 4 Core Engineering Deliverables
    # ==========================================
    s3 = prs.slides.add_slide(blank_layout)
    set_bg(s3)
    add_header(s3, "Core Technical Responsibilities: The 4 Engineering Pillars")

    pillars = [
        ("1. Flag Detection & Classification",
         "Object Detection & Recognition",
         "• Detect 4 distinct flags laid flat on the ground\n• High altitude challenge: 50m to 100m AGL\n• Classify target flag (e.g. Egypt Flag) vs distractors\n• Real-time inference on high-res camera frames",
         ACCENT_CYAN),
        ("2. Target Geo-referencing",
         "Coordinate Transformation & Raycasting",
         "• Convert (u, v) image pixel coordinates into WGS-84 (Lat, Lon)\n• Fuse UAV GPS + Altitude + Attitude (Roll/Pitch/Yaw) + Gimbal\n• Target accuracy requirement: Error < 20m for max 10 pts per flag\n• Outlier rejection using Median/Kalman filtering",
         ACCENT_AMBER),
        ("3. Precision Airdrop Guidance",
         "Target Hand-off & Drop Timing",
         "• Guide UAV flight controller to target flag coordinates\n• Rule constraint: Must drop payload from altitude >= 50m\n• High accuracy scoring: Landing within 5m radius\n• Send MAVLink servo command for payload release",
         ACCENT_GREEN),
        ("4. Formal Engineering Reviews",
         "Technical Reports & Flight Proof",
         "• PDR (March 20): Vision architecture & GSD calculations\n• CDR (April 10): Deep algorithmic design & simulation results\n• FRR (May 22): 4-minute flight test video proving live detection\n• On-site Presentation: 15 min presentation + Q&A",
         ACCENT_PURPLE),
    ]

    for i, (title, sub, details, col) in enumerate(pillars):
        row = i // 2
        col_idx = i % 2
        px = 0.8 + (col_idx * 6.0)
        py = 1.7 + (row * 2.6)
        add_card(s3, px, py, 5.733, 2.4, bg=CARD_BG, border=CARD_BORDER)

        # Content
        tbox = s3.shapes.add_textbox(Inches(px + 0.2), Inches(py + 0.15), Inches(5.3), Inches(2.1))
        tf = tbox.text_frame
        p_t = tf.paragraphs[0]
        p_t.text = title
        p_t.font.size = Pt(14)
        p_t.font.bold = True
        p_t.font.color.rgb = col
        p_t.font.name = "Segoe UI"

        p_s = tf.add_paragraph()
        p_s.text = sub.upper()
        p_s.font.size = Pt(9)
        p_s.font.bold = True
        p_s.font.color.rgb = TEXT_MUTED
        p_s.font.name = "Segoe UI"

        for line in details.split("\n"):
            p_d = tf.add_paragraph()
            p_d.text = line
            p_d.font.size = Pt(10.5)
            p_d.font.color.rgb = TEXT_LIGHT
            p_d.font.name = "Segoe UI"

    set_notes(s3, """بشكل عملي ومباشر، إحنا مطلوب مننا 4 حاجات مفيش غيرهم:
الأولى: الكاميرا وهي طايرة تكشف الـ 4 أعلام وتحدد كل علم ده بتاع إيه (زي علم مصر وغيره).
الثانية: الكاميرا بتشوف بيكسلات على الشاشة.. إحنا وظيفتنا نحول البيكسل ده لإحداثي GPS حقيقي على خريطة الأرض عشان الحكام يقيسوا المسافة.
الثالثة: نساعد الطيارة إنها ترمي الشحنة من ارتفاع 50 متر وتنزل جنب العلم المستهدف بالظبط.
الرابعة: نوثق ده هندسياً بالمعادلات والرسومات في تقارير المسابقة الرسمية PDR و CDR.""")

    # ==========================================
    # SLIDE 4: Target & Aerial Dataset Specs
    # ==========================================
    s4 = prs.slides.add_slide(blank_layout)
    set_bg(s4)
    add_header(s4, "Target Specifications & The High-Altitude Aerial Challenge")

    # Left: Target & Flight Constraints
    add_card(s4, 0.8, 1.7, 5.7, 5.2, bg=CARD_BG, border=CARD_BORDER)
    lbox = s4.shapes.add_textbox(Inches(1.0), Inches(1.85), Inches(5.3), Inches(4.8))
    tf_l = lbox.text_frame
    p = tf_l.paragraphs[0]
    p.text = "TARGET RULES & FLIGHT CONSTRAINTS"
    p.font.size = Pt(13)
    p.font.bold = True
    p.font.color.rgb = ACCENT_CYAN
    p.font.name = "Segoe UI"

    c_points = [
        ("Target Object:", "National Flags (e.g. Egyptian flag shown in Annex C.2)"),
        ("Flag Dimensions:", "2.0 meters Width x 1.0 meter Height"),
        ("Deployment:", "Laid completely flat on ground (Nadir 90° view)"),
        ("Flight Altitude Window:", "50m to 100m Above Ground Level (AGL)"),
        ("Strict Penalty:", "-5 Points deduction every time UAV drops below 50m!"),
        ("Search Zone:", "Rectangular polygon defined by 4 GPS Waypoints (WP1 - WP4)"),
        ("Airfield Surface:", "Desert sand, runway asphalt, patchy grass (October Airport)"),
        ("Lighting Condition:", "Intense July desert sunlight with high glare & harsh shadows"),
    ]
    for lbl, val in c_points:
        p_lbl = tf_l.add_paragraph()
        p_lbl.text = f"• {lbl} "
        p_lbl.font.size = Pt(11)
        p_lbl.font.bold = True
        p_lbl.font.color.rgb = TEXT_WHITE
        p_lbl.font.name = "Segoe UI"
        run = p_lbl.add_run()
        run.text = val
        run.font.bold = False
        run.font.color.rgb = TEXT_LIGHT

    # Right: Optics & GSD Calculation
    add_card(s4, 6.8, 1.7, 5.7, 5.2, bg=CARD_BG, border=CARD_BORDER)
    rbox = s4.shapes.add_textbox(Inches(7.0), Inches(1.85), Inches(5.3), Inches(4.8))
    tf_r = rbox.text_frame
    p_r = tf_r.paragraphs[0]
    p_r.text = "OPTICS, RESOLUTION & TARGET PIXEL SIZE"
    p_r.font.size = Pt(13)
    p_r.font.bold = True
    p_r.font.color.rgb = ACCENT_AMBER
    p_r.font.name = "Segoe UI"

    calc_points = [
        ("Sensor Spec:", "Sony 1/1.7\" (7.53mm width) @ 4K / FHD resolution"),
        ("Focal Length:", "f = 4.5mm (Siyi A8 Mini Gimbal Camera)"),
        ("Ground Resolution @ 50m:", "GSD ≈ 2.1 cm/pixel"),
        ("Target Size @ 50m:", "Flag occupies approx. 95 x 48 pixels in frame"),
        ("Ground Resolution @ 100m:", "GSD ≈ 4.3 cm/pixel"),
        ("Target Size @ 100m:", "Flag occupies approx. 47 x 24 pixels in frame"),
        ("Engineering Takeaway:", "This is a 'Small Object Detection' problem! Standard COCO-trained models will fail. We need a specialized high-altitude dataset with top-down nadir viewpoints.")
    ]
    for lbl, val in calc_points:
        p_lbl = tf_r.add_paragraph()
        p_lbl.text = f"• {lbl} "
        p_lbl.font.size = Pt(11)
        p_lbl.font.bold = True
        p_lbl.font.color.rgb = TEXT_WHITE
        p_lbl.font.name = "Segoe UI"
        run = p_lbl.add_run()
        run.text = val
        run.font.bold = False
        run.font.color.rgb = ACCENT_CYAN if "Takeaway" in lbl else TEXT_LIGHT

    set_notes(s4, """ندخل في تفاصيل الداتاسيت اللي هنشتغل عليها، ودي نقطة جوهرية:
إحنا مش بنعمل Detection لأعلام مرفوعة على ساريات في الشارع! الأعلام هتكون مفرودة على الأرض وأبعادها 2 متر في 1 متر.
وبما إن المسابقة بتمنعنا نطير تحت 50 متر وفيه غرامة خصم نقط، فالعلم في الكاميرا هيظهر صغير جداً (بين 50 لـ 100 بيكسل).
ده معناه إننا محتاجين داتاسيت متصورة Top-down عمودية من درونات، على خلفيات زي رمل الصحراء والأسفلت، وتراعي الإضاءة القوية وشمس مصر في شهر يوليو.""")

    # ==========================================
    # SLIDE 5: Immediate Mission: Dataset Sprint
    # ==========================================
    s5 = prs.slides.add_slide(blank_layout)
    set_bg(s5)
    add_header(s5, "Immediate Mission: Dataset Sprint (Now until Next Wednesday)")

    # Banner Goal
    add_badge(s5, 0.8, 1.65, "SPRINT GOAL: 500+ LABELED HIGH-ALTITUDE TOP-DOWN FLAG SAMPLES", bg_color=ACCENT_GREEN, text_color=BG_DARK, font_size=11, width=7.0, height=0.38)

    # 4 Action Tracks
    tracks = [
        ("Track A: Public Drone Repositories",
         "Roboflow, VisDrone, DOTA, Kaggle",
         "• Scrape public drone imagery for national flags\n• Filter strictly for Top-Down (Nadir) angles\n• Reject oblique or side-angle flag pole images\n• Standardize labels into YOLO format (Class ID, x_center, y_center, w, h)",
         ACCENT_CYAN),
        ("Track B: Synthetic Dataset Generation",
         "Photorealistic Compositing Pipeline",
         "• Crop high-res textures of expected flags\n• Overlay flags onto satellite & aerial tiles of desert & tarmac\n• Scale correctly according to simulated GSD (50-100m)\n• Apply random perspective warp, shadows, and noise",
         ACCENT_AMBER),
        ("Track C: Real-world Drone Test Captures",
         "Physical Test Flights with Mini Drone",
         "• Lay 1:1 or scaled test flags on sand and asphalt\n• Fly a small drone at 20m, 30m, and 50m altitudes\n• Capture video frames under direct afternoon Egyptian sun\n• Extract frames to build the ultimate Ground Truth test set",
         ACCENT_GREEN),
        ("Track D: Heavy Augmentation Pipeline",
         "Environmental Robustness",
         "• Color jitter (simulate severe desert sunlight & wash-out)\n• Motion blur & vibration effects (simulating multi-rotor thrust)\n• Random shadow injection (drone arms & landing gear shadows)\n• Cutout / Partial occlusion simulation",
         ACCENT_PURPLE),
    ]

    for i, (title, sub, details, col) in enumerate(tracks):
        row = i // 2
        col_idx = i % 2
        px = 0.8 + (col_idx * 6.0)
        py = 2.2 + (row * 2.35)
        add_card(s5, px, py, 5.733, 2.2, bg=CARD_BG, border=CARD_BORDER)

        tbox = s5.shapes.add_textbox(Inches(px + 0.2), Inches(py + 0.1), Inches(5.3), Inches(2.0))
        tf = tbox.text_frame
        p_t = tf.paragraphs[0]
        p_t.text = title
        p_t.font.size = Pt(13)
        p_t.font.bold = True
        p_t.font.color.rgb = col
        p_t.font.name = "Segoe UI"

        p_s = tf.add_paragraph()
        p_s.text = sub.upper()
        p_s.font.size = Pt(9)
        p_s.font.bold = True
        p_s.font.color.rgb = TEXT_MUTED
        p_s.font.name = "Segoe UI"

        for line in details.split("\n"):
            p_d = tf.add_paragraph()
            p_d.text = line
            p_d.font.size = Pt(10)
            p_d.font.color.rgb = TEXT_LIGHT
            p_d.font.name = "Segoe UI"

    # Wednesday Deliverable Footer Box
    add_card(s5, 0.8, 6.4, 11.733, 0.7, bg=CARD_BG_LIGHT, border=CARD_BORDER)
    w_box = s5.shapes.add_textbox(Inches(1.0), Inches(6.45), Inches(11.3), Inches(0.6))
    tf_w = w_box.text_frame
    p_w = tf_w.paragraphs[0]
    p_w.text = "WEDNESDAY SYNC DELIVERABLE: Every member brings their assigned subset of labeled images to merge on GitHub/Roboflow."
    p_w.font.size = Pt(11)
    p_w.font.bold = True
    p_w.font.color.rgb = ACCENT_CYAN
    p_w.font.name = "Segoe UI"

    set_notes(s5, """من النهاردة لحد يوم الأربعاء الجاي، كل تركيزنا هيكون منصب على الداتاسيت.
مش هنستنى لما الطيارة الكبيرة تخلص تصنيع؛ إحنا هنجيب صور من روبوفلو، وهنعمل تركيب Synthetic لصور أعلام على صور صحراء وأسفلت مأخوذة من جوجل إيرث ودرونات، ولو نقدر ننزل نصور بدرون صغير علم مفرود على الأرض من ارتفاعات مختلفة هنكون عملنا شغل ممتاز.
يوم الأربعاء الجاي عايزين نتقابل ومعانا داتاسيت أولية محترمة نبدأ ندرب عليها موديل الـ Baseline بتاعنا.""")

    # ==========================================
    # SLIDE 6: Hardware Stack & Vision Architecture
    # ==========================================
    s6 = prs.slides.add_slide(blank_layout)
    set_bg(s6)
    add_header(s6, "Hardware Stack & Onboard Vision Integration")

    hw_items = [
        ("Siyi A8 Mini", "4K Gimbal Camera", "siyi_a8.png",
         "• Sony 1/1.7\" Starlight sensor\n• 3-Axis Stabilized Gimbal\n• Nadir 90° lock eliminates vibration\n• RTSP stream over Ethernet / HDMI", ACCENT_CYAN),
        ("Raspberry Pi 5", "Companion Computer", "pi5.png",
         "• Broadcom 2.4GHz Quad-Core\n• Fast PCIe & USB 3 interfaces\n• Runs MAVLink bridge & Edge AI\n• Commands Airdrop release servo", ACCENT_GREEN),
        ("Ubiquiti Bullet AC", "Airborne Video Link", "bullet_ac.png",
         "• 5GHz Dual-band WiFi radio\n• 300+ Mbps high-speed throughput\n• Low-latency HD streaming to GCS\n• Lightweight & rugged for UAVs", ACCENT_AMBER),
        ("Ubiquiti LiteBeam", "GCS Ground Antenna", "litebeam_ac.png",
         "• High-gain directional antenna\n• Reliable 1-2 km operating range\n• Matches ICMTC rule 4.1.6\n• Connects directly to GCS laptop", ACCENT_PURPLE),
    ]

    for i, (name, role, img_name, desc, col) in enumerate(hw_items):
        cx = 0.8 + (i * 3.0)
        card = add_card(s6, cx, 1.7, 2.75, 4.3, bg=CARD_BG, border=CARD_BORDER)

        # White inner card for hardware picture
        pic_card = s6.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(cx + 0.15), Inches(1.85), Inches(2.45), Inches(1.5))
        pic_card.fill.solid()
        pic_card.fill.fore_color.rgb = RGBColor(255, 255, 255)
        pic_card.line.fill.background()

        # Add image
        img_path = DATA_DIR / img_name
        if img_path.exists():
            s6.shapes.add_picture(str(img_path), Inches(cx + 0.35), Inches(1.9), height=Inches(1.4))

        # Text below
        tbox = s6.shapes.add_textbox(Inches(cx + 0.15), Inches(3.45), Inches(2.45), Inches(2.4))
        tf = tbox.text_frame
        p_n = tf.paragraphs[0]
        p_n.text = name
        p_n.font.size = Pt(13)
        p_n.font.bold = True
        p_n.font.color.rgb = col
        p_n.font.name = "Segoe UI"

        p_r = tf.add_paragraph()
        p_r.text = role.upper()
        p_r.font.size = Pt(8.5)
        p_r.font.bold = True
        p_r.font.color.rgb = TEXT_MUTED
        p_r.font.name = "Segoe UI"

        for line in desc.split("\n"):
            p_d = tf.add_paragraph()
            p_d.text = line
            p_d.font.size = Pt(9.5)
            p_d.font.color.rgb = TEXT_LIGHT
            p_d.font.name = "Segoe UI"

    # Processing Flexibility Banner
    add_card(s6, 0.8, 6.2, 11.733, 0.85, bg=CARD_BG_LIGHT, border=CARD_BORDER)
    flx_box = s6.shapes.add_textbox(Inches(1.0), Inches(6.25), Inches(11.3), Inches(0.75))
    tf_f = flx_box.text_frame
    p_f = tf_f.paragraphs[0]
    p_f.text = "FLEXIBLE HYBRID ARCHITECTURE: Thanks to Ubiquiti 300+ Mbps link, we can either run inference directly Onboard Pi 5 (using NCNN / ONNX Runtime) OR offload high-res stream to a Ground Station GPU laptop with zero lag!"
    p_f.font.size = Pt(10.5)
    p_f.font.bold = True
    p_f.font.color.rgb = ACCENT_CYAN
    p_f.font.name = "Segoe UI"

    set_notes(s6, """الهاردوير اللي معانا ممتاز جداً وبيدينا ميزة تنافسية ضخمة:
كاميرا Siyi A8 Mini فيها جيمبال 3 محاور، وده بيلغي اهتزازات المراوح وبيثبت الكاميرا عمودياً 90 درجة بالظبط.
الراسبيري باي 5 عقل مدبر سريع ومستقر.
والأهم: شبكة Ubiquiti بتدينا سرعة 300 ميجا بايت في الثانية لمسافة 2 كم، وده معناه نقدر نشغل الموديل على الطيارة أو نبعت الفيديو لايف للابتوب المحطة الأرضية بكارت شاشة خارجي ونحلل الصورة هناك بدون أي تأخير!""")

    # ==========================================
    # SLIDE 7: Option A: Individual Specialization
    # ==========================================
    s7 = prs.slides.add_slide(blank_layout)
    set_bg(s7)
    add_header(s7, "Operating Model — Option A: Individual Specialization")

    # Subtitle
    add_badge(s7, 0.8, 1.6, "OPTION A: 1 ENGINEER = 1 DEDICATED MODULE (SOLO OWNERSHIP)", bg_color=ACCENT_AMBER, text_color=BG_DARK, font_size=10, width=5.5, height=0.35)

    # 7 Member boxes
    roles_7 = [
        ("Engineer 1: Dataset Lead", "Scrapes, filters, synthesizes & annotates the high-altitude aerial dataset.", ACCENT_CYAN),
        ("Engineer 2: Model Training Lead", "Trains & tunes YOLOv8/v11 architectures, optimizes mAP on small targets.", ACCENT_CYAN),
        ("Engineer 3: Model Optimization Lead", "Quantization, ONNX / NCNN / TensorRT export for ultra-fast Pi 5 runtime.", ACCENT_CYAN),
        ("Engineer 4: Geo-referencing Math Lead", "Develops Pinhole raycasting math, attitude rotation matrices & GPS projection.", ACCENT_AMBER),
        ("Engineer 5: MAVLink Integration Lead", "PyMAVLink listener, UAV telemetry sync, and servo airdrop command trigger.", ACCENT_AMBER),
        ("Engineer 6: Simulation & Testing Lead", "Gazebo / SITL virtual environment, synthetic targets & error benchmarking.", ACCENT_GREEN),
        ("Engineer 7: Technical Documentation Lead", "Owns PDR & CDR system diagrams, video production & presentation slide deck.", ACCENT_PURPLE),
    ]

    for i, (r_title, r_desc, col) in enumerate(roles_7):
        ry = 2.1 + (i * 0.58)
        card = add_card(s7, 0.8, ry, 7.5, 0.52, bg=CARD_BG, border=CARD_BORDER)
        rbox = s7.shapes.add_textbox(Inches(1.0), Inches(ry + 0.05), Inches(7.1), Inches(0.45))
        tf = rbox.text_frame
        p = tf.paragraphs[0]
        p.text = f"{r_title}: "
        p.font.size = Pt(10)
        p.font.bold = True
        p.font.color.rgb = col
        p.font.name = "Segoe UI"
        run = p.add_run()
        run.text = r_desc
        run.font.bold = False
        run.font.color.rgb = TEXT_LIGHT

    # Pros & Cons Sidebar Card
    add_card(s7, 8.6, 2.1, 3.933, 4.8, bg=CARD_BG_LIGHT, border=CARD_BORDER)
    pc_box = s7.shapes.add_textbox(Inches(8.8), Inches(2.2), Inches(3.5), Inches(4.5))
    tf_pc = pc_box.text_frame
    p_h = tf_pc.paragraphs[0]
    p_h.text = "PROS & CONS ASSESSMENT"
    p_h.font.size = Pt(12)
    p_h.font.bold = True
    p_h.font.color.rgb = ACCENT_AMBER
    p_h.font.name = "Segoe UI"

    pros_cons = [
        ("PROS:", [
            "Clear individual accountability",
            "Deep focus on a single subject",
            "Easy to track individual effort"
        ], ACCENT_GREEN),
        ("CONS & RISKS:", [
            "Single Point of Failure (SPOF): If 1 member gets sick/exams, their module stops completely",
            "Severe integration friction at the end",
            "Members work in silos without cross-context"
        ], ACCENT_RED),
    ]
    for section_title, bullets, scol in pros_cons:
        p_st = tf_pc.add_paragraph()
        p_st.text = section_title
        p_st.font.size = Pt(11)
        p_st.font.bold = True
        p_st.font.color.rgb = scol
        p_st.font.name = "Segoe UI"
        for b in bullets:
            p_b = tf_pc.add_paragraph()
            p_b.text = f"• {b}"
            p_b.font.size = Pt(9.5)
            p_b.font.color.rgb = TEXT_LIGHT
            p_b.font.name = "Segoe UI"

    set_notes(s7, """عندنا طريقتين لتنظيم شغلنا كـ 7 مهندسين:
الأوبشن الأول: إن كل واحد فينا يمسك موديول مستقل: مهندس للداتا، مهندس للتدريب، مهندس للـ Optimization، مهندس لمعادلات الجيو-ريفرنسنج، مهندس للماف لينك والطيار الآلي، مهندس للسيموليشن، ومهندس للتوثيق والتقارير.
النظام ده ميزته إن كل واحد عارف تسليمه إيه بالظبط ومفيش تشتيت، لكن عيبه إن وقت دمج الأكواد (Integration) ممكن نلاقي مشاكل لو حد اتأخر أو حصله ظرف.""")

    # ==========================================
    # SLIDE 8: Option B: Two Specialized Squads (Recommended)
    # ==========================================
    s8 = prs.slides.add_slide(blank_layout)
    set_bg(s8)
    add_header(s8, "Operating Model — Option B: Two Specialized Squads (Recommended)")

    add_badge(s8, 0.8, 1.6, "OPTION B: 2 MULTI-DISCIPLINARY SQUADS (COLLABORATIVE VELOCITY)", bg_color=ACCENT_GREEN, text_color=BG_DARK, font_size=10, width=6.2, height=0.35)

    # Squad 1 Card
    add_card(s8, 0.8, 2.1, 4.5, 4.4, bg=CARD_BG, border=CARD_BORDER)
    s1_box = s8.shapes.add_textbox(Inches(1.0), Inches(2.25), Inches(4.1), Inches(4.1))
    tf1 = s1_box.text_frame
    p = tf1.paragraphs[0]
    p.text = "SQUAD 1: PERCEPTION & AI"
    p.font.size = Pt(13)
    p.font.bold = True
    p.font.color.rgb = ACCENT_CYAN
    p.font.name = "Segoe UI"

    p_sub = tf1.add_paragraph()
    p_sub.text = "3-4 Members • The Eyes of the UAV"
    p_sub.font.size = Pt(9.5)
    p_sub.font.bold = True
    p_sub.font.color.rgb = TEXT_MUTED
    p_sub.font.name = "Segoe UI"

    s1_tasks = [
        "• Aerial Dataset mining, synthesis & augmentation",
        "• Model training (YOLOv8/v11 nano/small)",
        "• Model evaluation (mAP@0.5 on small targets)",
        "• Model quantization & deployment on Pi 5",
        "• RTSP video ingestion & frame pre-processing",
        "\nDeliverable Output Contract:\nContinuous stream of target detections:\nBounding Box [u_center, v_center] + Class"
    ]
    for line in s1_tasks:
        p_t = tf1.add_paragraph()
        p_t.text = line
        p_t.font.size = Pt(9.5)
        p_t.font.color.rgb = ACCENT_CYAN if "Deliverable" in line else TEXT_LIGHT
        p_t.font.name = "Segoe UI"

    # Middle Interface Card (The API Contract)
    add_card(s8, 5.5, 2.8, 2.3, 3.0, bg=CARD_BG_LIGHT, border=CARD_BORDER)
    mid_box = s8.shapes.add_textbox(Inches(5.55), Inches(2.9), Inches(2.2), Inches(2.8))
    tf_m = mid_box.text_frame
    p_m = tf_m.paragraphs[0]
    p_m.text = "API CONTRACT"
    p_m.font.size = Pt(11)
    p_m.font.bold = True
    p_m.font.color.rgb = ACCENT_AMBER
    p_m.font.name = "Segoe UI"

    mid_txt = [
        "Clean Inter-Squad Handshake:",
        "---------------------",
        "AI Squad sends:",
        "• u, v pixel center",
        "• flag_class_name",
        "• detection_timestamp",
        "---------------------",
        "Systems Squad receives & projects to GPS!"
    ]
    for t in mid_txt:
        p_t = tf_m.add_paragraph()
        p_t.text = t
        p_t.font.size = Pt(8.5)
        p_t.font.color.rgb = TEXT_LIGHT
        p_t.font.name = "Segoe UI"

    # Squad 2 Card
    add_card(s8, 8.0, 2.1, 4.5, 4.4, bg=CARD_BG, border=CARD_BORDER)
    s2_box = s8.shapes.add_textbox(Inches(8.2), Inches(2.25), Inches(4.1), Inches(4.1))
    tf2 = s2_box.text_frame
    p2 = tf2.paragraphs[0]
    p2.text = "SQUAD 2: SYSTEMS & NAVIGATION"
    p2.font.size = Pt(13)
    p2.font.bold = True
    p2.font.color.rgb = ACCENT_GREEN
    p2.font.name = "Segoe UI"

    p2_sub = tf2.add_paragraph()
    p2_sub.text = "3-4 Members • The Brain & Hands"
    p2_sub.font.size = Pt(9.5)
    p2_sub.font.bold = True
    p2_sub.font.color.rgb = TEXT_MUTED
    p2_sub.font.name = "Segoe UI"

    s2_tasks = [
        "• Geo-referencing Pinhole raycasting math",
        "• UAV MAVLink attitude & altitude syncing",
        "• Outlier filtering (Kalman / Median filter)",
        "• Hand-off target coordinates to Autopilot",
        "• Airdrop servo release trigger mechanism",
        "\nDeliverable Output Contract:\nTarget GPS Coordinates (Lat, Lon) with error < 10m + Airdrop Trigger command"
    ]
    for line in s2_tasks:
        p_t = tf2.add_paragraph()
        p_t.text = line
        p_t.font.size = Pt(9.5)
        p_t.font.color.rgb = ACCENT_GREEN if "Deliverable" in line else TEXT_LIGHT
        p_t.font.name = "Segoe UI"

    # Bottom Banner
    add_card(s8, 0.8, 6.6, 11.7, 0.6, bg=CARD_BG_LIGHT, border=CARD_BORDER)
    b_box = s8.shapes.add_textbox(Inches(1.0), Inches(6.62), Inches(11.3), Inches(0.55))
    tf_b = b_box.text_frame
    p_b = tf_b.paragraphs[0]
    p_b.text = "WHY SQUADS WIN: Zero bottlenecks. Peer code reviews. If one member has exams, the squad maintains momentum."
    p_b.font.size = Pt(10.5)
    p_b.font.bold = True
    p_b.font.color.rgb = ACCENT_GREEN
    p_b.font.name = "Segoe UI"

    set_notes(s8, """الأوبشن الثاني، وهو أوبشن قوي جداً وشغال في الشركات الكبيرة:
إننا نقسم نفسنا لفريقين صغار (Squads):
فريق الذكاء الاصطناعي (AI Squad): 3 أو 4 مهندسين ماسكين من أول الداتاسيت، التدريب، حتى تشغيل الموديل بسرعة على الراسبيري باي.
فريق الملاحة والأنظمة (Systems Squad): 3 أو 4 مهندسين ماسكين حسابات الـ GPS، ربط الماف لينك بالفلايت كنترول، المحاكاة على السيموليشن، وميكانيزم الإسقاط.
النقطة الجميلة هنا إن نقطة التلاقي بين الفريقين واضحة ومحددة: فريق الـ AI هيدي لفريق الـ Systems بكسل العلم واسمه، وفريق الـ Systems يحوله لـ GPS ويتحكم في الطيارة!""")

    # ==========================================
    # SLIDE 9: Option Comparison & The Verdict
    # ==========================================
    s9 = prs.slides.add_slide(blank_layout)
    set_bg(s9)
    add_header(s9, "Trade-off Study: Option A vs. Option B Comparison Matrix")

    # Comparison Table
    table_shape = s9.shapes.add_table(5, 3, Inches(0.8), Inches(1.8), Inches(11.733), Inches(3.8))
    table = table_shape.table
    table.columns[0].width = Inches(3.2)
    table.columns[1].width = Inches(4.266)
    table.columns[2].width = Inches(4.266)

    headers = ["CRITERIA", "OPTION A: INDIVIDUAL OWNERSHIP", "OPTION B: TWO SQUADS (RECOMMENDED)"]
    for j, h in enumerate(headers):
        cell = table.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = CARD_BG_LIGHT
        p = cell.text_frame.paragraphs[0]
        p.text = h
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = ACCENT_CYAN if j == 0 else (TEXT_WHITE if j == 1 else ACCENT_GREEN)
        p.font.name = "Segoe UI"

    row_data = [
        ("Accountability & Redundancy", "Fragile: If 1 engineer is absent, that entire sub-system stalls.", "Resilient: Squad peers share context and cover for each other."),
        ("Integration Effort", "High friction: Must integrate 7 distinct codebases at the end.", "Low friction: Clean API contract (Pixel Bounding Box -> GPS Raycast)."),
        ("Learning Curve & Exposure", "Narrow: Member learns only their small slice of the project.", "Holistic: Members learn full-stack AI or full-stack Autonomous avionics."),
        ("Delivery Risk (PDR & CDR)", "High Risk of deadline slippage.", "Low Risk: Continuous parallel progress & testing."),
    ]

    for i, (crit, opt_a, opt_b) in enumerate(row_data):
        row_idx = i + 1
        for j, val in enumerate([crit, opt_a, opt_b]):
            cell = table.cell(row_idx, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = CARD_BG
            p = cell.text_frame.paragraphs[0]
            p.text = val
            p.font.size = Pt(10)
            p.font.bold = (j == 0)
            p.font.color.rgb = ACCENT_AMBER if j == 0 else (TEXT_LIGHT if j == 1 else ACCENT_GREEN)
            p.font.name = "Segoe UI"

    # Recommendation Card at Bottom
    add_card(s9, 0.8, 5.8, 11.733, 1.2, bg=CARD_BG_LIGHT, border=CARD_BORDER)
    r_box = s9.shapes.add_textbox(Inches(1.0), Inches(5.9), Inches(11.3), Inches(1.0))
    tf_r = r_box.text_frame
    p_rt = tf_r.paragraphs[0]
    p_rt.text = "OFFICIAL TEAM RECOMMENDATION: ADOPT OPTION B (TWO SQUADS)"
    p_rt.font.size = Pt(12)
    p_rt.font.bold = True
    p_rt.font.color.rgb = ACCENT_GREEN
    p_rt.font.name = "Segoe UI"

    p_rd = tf_r.add_paragraph()
    p_rd.text = "Dividing into 'AI Squad' and 'Systems Squad' guarantees we hit all PDR and CDR milestones safely, protects against mid-term exam disruptions, and ensures rapid integration with the main ORBIT Autonomous team."
    p_rd.font.size = Pt(10.5)
    p_rd.font.color.rgb = TEXT_LIGHT
    p_rd.font.name = "Segoe UI"

    set_notes(s9, """لو جينا نقارن بهدوء:
الأوبشن الأول فيه مخاطرة؛ لو مهندس الجيو-ريفرنسنج انشغل في امتحانات الميدتيرم، الجزئية كلها هتقف.
لكن في نظام الفريقين (Squads)، دايماً فيه 2 أو 3 فاهمين نفس الكود وشغالين مع بعض، ونقطة الربط بيننا هي مجرد سطرين كود (Bounding Box يتبعت لمعادلة الـ GPS).
أنا برشح نشتغل بنظام الفريقين، وهنفتح باب التصويت دلوقتي عشان نتفق مع بعض.""")

    # ==========================================
    # SLIDE 10: Phased Roadmap & Official Deadlines
    # ==========================================
    s10 = prs.slides.add_slide(blank_layout)
    set_bg(s10)
    add_header(s10, "Phased Roadmap & Official Competition Milestones")

    phases = [
        ("Phase 0: Dataset Sprint", "Now – Nov 26", "Mine, augment & annotate 500+ aerial flag images; establish Roboflow & GitHub.", ACCENT_CYAN),
        ("Phase 1: Baseline & Sim", "Dec 2026", "Train YOLOv8n baseline; setup Gazebo/AirSim simulation with virtual ground flags.", ACCENT_AMBER),
        ("Phase 2: Pi 5 & MAVLink", "Jan – Feb 2027", "Port detector to Pi 5; read live MAVLink attitude; build Raycasting geo-ref engine.", ACCENT_GREEN),
        ("Phase 3: PDR Deliverable", "March 20, 2026", "Submit 15-page Preliminary Design Report (Vision architecture, GSD calculations).", ACCENT_PURPLE),
        ("Phase 4: CDR Deliverable", "April 10, 2026", "Submit 25-page Critical Design Report (Full algorithms, simulation benchmarks).", ACCENT_AMBER),
        ("Phase 5: FRR & Flight Video", "May 22, 2026", "Submit 4-min flight proof video showing live flag detection from >= 50m AGL.", ACCENT_RED),
        ("Phase 6: Live Demonstration", "July 11–16, 2026", "Demonstration Event at Military Technical College & October Airfield. WIN IT!", ACCENT_GREEN),
    ]

    for i, (p_title, p_date, p_desc, col) in enumerate(phases):
        py = 1.7 + (i * 0.76)
        add_card(s10, 0.8, py, 11.733, 0.68, bg=CARD_BG, border=CARD_BORDER)

        tbox = s10.shapes.add_textbox(Inches(1.0), Inches(py + 0.08), Inches(11.3), Inches(0.55))
        tf = tbox.text_frame
        p = tf.paragraphs[0]
        p.text = f"{p_title}  "
        p.font.size = Pt(11)
        p.font.bold = True
        p.font.color.rgb = col
        p.font.name = "Segoe UI"

        run_d = p.add_run()
        run_d.text = f"[{p_date}] : "
        run_d.font.bold = True
        run_d.font.color.rgb = TEXT_WHITE

        run_desc = p.add_run()
        run_desc.text = p_desc
        run_desc.font.bold = False
        run_desc.font.color.rgb = TEXT_LIGHT

    set_notes(s10, """دي خارطة الطريق بتاعتنا من النهاردة لحد أيام المسابقة في شهر يوليو 2026:
المواعيد دي رسمية وإجبارية من الكلية الفنية العسكرية، وأي تأخير في تسليم PDR أو CDR ممكن يستبعد الفريق.
الميزة الكبيرة إننا لو التزمنا بالخطة دي، هنكون مخلصين كل البرمجة والمحاكاة قبل شهر أبريل، ويبقى قدامنا شهرين كاملين للطيران الميداني وتضبيط التفاصيل في المطار.""")

    # ==========================================
    # SLIDE 11: Call to Action & Meeting Decisions
    # ==========================================
    s11 = prs.slides.add_slide(blank_layout)
    set_bg(s11)
    add_header(s11, "Meeting Decisions & Next Steps (Call to Action)")

    decisions = [
        ("Decision 1: Operating Model Selection",
         "Vote and lock in either Option A (Individual) or Option B (Squads). Assign names to squads immediately.",
         ACCENT_CYAN),
        ("Decision 2: Dataset Task Distribution",
         "Assign specific tracks for Wednesday: who scrapes Roboflow/VisDrone, who generates synthetic data, who handles augmentation.",
         ACCENT_AMBER),
        ("Decision 3: Wednesday Sync Meeting",
         "Set exact time for Wednesday review to merge all datasets, verify annotations, and kick off YOLO baseline training.",
         ACCENT_GREEN),
        ("Infrastructure: Repositories & Tools",
         "Setup shared GitHub repository, Roboflow project workspace, and Notion/Trello Kanban board.",
         ACCENT_PURPLE),
    ]

    for i, (title, desc, col) in enumerate(decisions):
        cy = 1.8 + (i * 1.15)
        add_card(s11, 0.8, cy, 11.733, 1.0, bg=CARD_BG, border=CARD_BORDER)

        tbox = s11.shapes.add_textbox(Inches(1.1), Inches(cy + 0.12), Inches(11.1), Inches(0.8))
        tf = tbox.text_frame
        p = tf.paragraphs[0]
        p.text = title
        p.font.size = Pt(13)
        p.font.bold = True
        p.font.color.rgb = col
        p.font.name = "Segoe UI"

        p_d = tf.add_paragraph()
        p_d.text = desc
        p_d.font.size = Pt(10.5)
        p_d.font.color.rgb = TEXT_LIGHT
        p_d.font.name = "Segoe UI"

    # Bottom Inspirational Card
    add_card(s11, 0.8, 6.4, 11.733, 0.7, bg=CARD_BG_LIGHT, border=CARD_BORDER)
    c_box = s11.shapes.add_textbox(Inches(1.0), Inches(6.45), Inches(11.3), Inches(0.6))
    tf_c = c_box.text_frame
    p_c = tf_c.paragraphs[0]
    p_c.text = "ORBIT UAV: We have the best hardware (Siyi 4K, Pi 5, Ubiquiti) and the largest team. Let's build the winning CV system!"
    p_c.font.size = Pt(11)
    p_c.font.bold = True
    p_c.font.color.rgb = ACCENT_CYAN
    p_c.font.name = "Segoe UI"

    set_notes(s11, """في نهاية الميتنج، محتاجين نطلع بثلاث قرارات واضحة:
1. نتفق على طريقة توزيع الشغل ونثبت مين شغال مع مين.
2. كل واحد فينا يعرف حصته من صور الأعلام اللي هيجمعها من هنا ليوم الأربعاء.
3. نثبت ميعاد ميتنج الأربعاء الجاي عشان نعمل دمج للداتاسيت ونحتفل بأول خطوة نجاح حقيقية.
إحنا معانا أقوى عتاد ومعانا تيم قوي.. يلا بينا نكسب المسابقة دي!""")

    # Save presentation
    output_path = PROJECT_DIR / "ORBIT_CV_Team_Strategy_ICMTC2026.pptx"
    prs.save(str(output_path))
    print(f"Presentation successfully generated at: {output_path}")


if __name__ == "__main__":
    create_deck()
