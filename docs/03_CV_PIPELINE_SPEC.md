# 03 - المواصفات الفنية لخوارزميات الرؤية وحساب الإحداثيات (CV Pipeline Spec)
**Detailed Mathematical & Algorithmic Formulation**

---

## 1. حسابات دقة الاستشعار على الارتفاع (GSD & Camera Optics)

الشرط الأساسي في المسابقة: الطيران على ارتفاع بين **50 و 100 متر فوق مستوى الأرض (AGL)**، ومقاس العلم المستهدف هو **$2 \times 1\text{ m}$**.

### معادلة الـ Ground Sample Distance (GSD):
$$\text{GSD} = \frac{S_w \cdot H \cdot 100}{F \cdot I_w} \quad [\text{cm/pixel}]$$
حيث:
* $S_w$: عرض سنسور الكاميرا (Sensor width in mm) = حوالي $7.53\text{ mm}$ (سنسور سوني 1/1.7" في كاميرا Siyi A8 Mini).
* $H$: ارتفاع الطيران بالأمتار ($50\text{ m}$ إلى $100\text{ m}$).
* $F$: البعد البؤري للعدسة (Focal length in mm) = حوالي $4.5\text{ mm}$.
* $I_w$: عرض الصورة بالبيكسل (Image width) = $3840\text{ pixels}$ في دقة 4K (أو $1920\text{ pixels}$ في FHD).

### النتائج العملية لحجم العلم في الصورة:
* **على ارتفاع 50 متر:** تكون قيمة الـ $\text{GSD} \approx 2.1\text{ cm/pixel}$.
  * مقاس العلم على الشاشة ($2\text{ m} \times 1\text{ m}$) سيشغل تقريباً **$95 \times 48\text{ pixels}$**.
* **على ارتفاع 100 متر:** تكون قيمة الـ $\text{GSD} \approx 4.3\text{ cm/pixel}$.
  * مقاس العلم على الشاشة سيشغل تقريباً **$47 \times 24\text{ pixels}$**.

> **استنتاج هندسي:** الحجم كافٍ جداً لشبكة YOLOv8/v11 لاكتشاف العلم وتصنيف ملامحه بوضوح طالما أن الجيمبال مانع للاهتزاز وزاوية الكاميرا عمودية.

---

## 2. خوارزمية تحديد الإحداثيات الجغرافية (Geo-referencing Raycasting)

لتحديد إحداثيات العلم جغرافياً $(Lat_t, Lon_t)$ بدقة خطأ أقل من 20 متراً من ارتفاع 50-100م:

```text
[Pixel Coordinates (u, v)] 
            ↓ (Camera Intrinsic Matrix K)
[Camera Ray Vector V_cam] 
            ↓ (Gimbal & UAV Rotation Matrix R_b_c, R_ned_b)
[World Ray Vector V_ned] 
            ↓ (Intersection with Ground Plane Z = 0)
[Local Displacement (ΔNorth, ΔEast)] 
            ↓ (WGS84 Geodetic Projection)
[Target GPS: Latitude, Longitude]
```

### الخطوات الرياضية:
1. **متجه الشعاع في نظام الكاميرا (Camera Frame):**
   $$V_{cam} = K^{-1} \cdot \begin{bmatrix} u \\ v \\ 1 \end{bmatrix}$$
   حيث $K$ هي مصفوفة المعايرة الداخلية للكاميرا (Camera Matrix).

2. **التحويل لنظام الإحداثيات المحلي (Local NED Frame):**
   $$V_{ned} = R_{body}^{ned}(\phi, \theta, \psi) \cdot R_{cam}^{body} \cdot V_{cam}$$
   حيث:
   * $\phi, \theta, \psi$: زوايا الميل (Roll, Pitch, Yaw) القادمة من فلايت كنترول الطائرة لحظة التقاط الفريم.
   * $R_{cam}^{body}$: مصفوفة دوران الجيمبال بالنسبة لشاسيه الطائرة (عادةً زاوية Pitch = $-90^\circ$ للأسفل).

3. **تقاطع الشعاع مع سطح الأرض (Ground Intersection):**
   باعتبار ارتفاع الطائرة فوق مستوى الهدف هو $H$:
   $$\lambda = \frac{-H}{(V_{ned})_z}$$
   $$\begin{bmatrix} \Delta North \\ \Delta East \end{bmatrix} = \lambda \cdot \begin{bmatrix} (V_{ned})_x \\ (V_{ned})_y \end{bmatrix}$$

4. **التحويل إلى إحداثيات GPS (WGS84):**
   $$\Delta Lat = \frac{\Delta North}{R_E}$$
   $$\Delta Lon = \frac{\Delta East}{R_E \cdot \cos(Lat_{uav})}$$
   $$Lat_{target} = Lat_{uav} + \Delta Lat \cdot \frac{180}{\pi}$$
   $$Lon_{target} = Lon_{uav} + \Delta Lon \cdot \frac{180}{\pi}$$
   حيث $R_E \approx 6378137\text{ m}$ (نصف قطر الأرض).

---

## 3. تنقية وتصفية القراءات (Clustering & Outlier Rejection)

أثناء تحليق الطائرة ومسح المستطيل، سيتم التقاط نفس العلم في عشرات الإطارات المتتالية.
لضمان أعلى دقة وتفادي أي قراءة شاذة ناتجة عن هبة رياح مفاجئة:
1. تجميع كل الإحداثيات المحسوبة لكل فئة علم محددة.
2. استبعاد القراءات الشاذة باستخدام **RANSAC** أو قياس المسافة الإقليدية من المتوسط.
3. حساب الوسيط الهندسي (**Median Filter**) للنقاط المتبقية لإنتاج إحداثي نهائي فائق الاستقرار.
