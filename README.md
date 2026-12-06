# ORBIT UAV Team - Computer Vision & Mission Architecture
**ICMTC 2026 (10th International Competition of the Military Technical College) — Multi Rotors Challenge (UAVC-9)**

---

## 📌 عن المشروع (Project Brief)
هذا المستودع يحتوي على التوثيق الهندسي، معمارية النظام، وخوارزميات الرؤية الحاسوبية (Computer Vision) والتحكم الذاتي لفريق **ORBIT** المشارك في مسابقة الكلية الفنية العسكرية **ICMTC 2026**.

الهدف الأساسي لتيم الـ CV هو إنجاز **Mission 2 (Reconnaissance & Airdrop)** بكفاءة تامة، والتي تشمل:
1. **كشف وتصنيف 4 أعلام مختلفة (Flag Detection & Classification)** من ارتفاع 50 إلى 100 متر فوق سطح الأرض.
2. **حساب إحداثيات الأهداف الجغرافية (Target Geo-referencing)** بدقة خطأ < 20 متراً للحصول على الدرجة الكاملة (80 نقطة).
3. **توجيه إسقاط الشحنة (Precision Payload Delivery Assist)** بدقة أقل من 5 أمتار من العلم المستهدف.
4. **التكامل مع باقي التيام (Autonomous, Embedded, Mechanical, Power)** لضمان طيران آلي 100% وتحقيق درجات الأوتونومي الكاملة.

---

## 🗂️ هيكل المجلدات والتوثيق (Repository Structure)

```text
orbit drone/
├── README.md                      # الدليل الإرشادي الرئيسي
├── requirements.txt               # المكتبات البرمجية المطلوبة
├── docs/                          # التوثيق الهندسي الشامل
│   ├── 01_PROJECT_OVERVIEW.md     # ملخص المسابقة، القوانين، ونظام الدرجات التفصيلي
│   ├── 02_SYSTEM_ARCHITECTURE.md  # معمارية الهاردوير وطريقة ربط المكونات
│   ├── 03_CV_PIPELINE_SPEC.md     # المواصفات الفنية للخوارزميات والـ Geo-referencing
│   ├── 04_TEAM_INTEGRATION.md     # بروتوكول التعاون والتنسيق بين تيم الـ CV وباقي الفرق
│   ├── 05_ACTIONABLE_ROADMAP.md   # خطة العمل التنفيذية والمواعيد النهائية (Deadlines)
│   └── 06_CV_TEAM_PRESENTATION.md # العرض التقديمي للاجتماع التعريفي بالتيم وخطة العمل
├── config/                        # ملفات الإعدادات والمعايرة
│   ├── camera_calibration.yaml    # معاملات الكاميرا والجيمبال
│   └── settings.yaml              # إعدادات النظام وشبكة الاتصال
├── src/                           # الأكواد المصدرية
│   ├── detection/                 # نماذج وكود الكشف عن الأعلام (YOLOv8/v11)
│   ├── georeferencing/            # معادلات الإسقاط الهندسي وتحويل البيكسل لـ GPS
│   ├── communication/             # ربط الـ MAVLink وقراءة قراءات الطيار الآلي
│   └── utils/                     # سحب الستريم من كاميرا Siyi A8 Mini وفلاتر الصورة
├── data/                          # مجلد البيانات والأوزان المدربة
│   └── weights/                   # نماذج الـ AI المدربة (.pt, .onnx, .engine)
└── tests/                         # اختبارات المحاكاة والوحدات البرمجية
```

---

## 🛠️ المكونات الرئيسية للدرون (Hardware Stack)

| المكون | الموديل | الوظيفة ودورها مع الـ CV |
| :--- | :--- | :--- |
| **Gimbal Camera** | **Siyi A8 Mini** | كاميرا بدقة 4K سنسور سوني، مزودة بجيمبال ثلاثي المحاور يمنع الاهتزاز ويوجه الكاميرا رأسياً للأسفل (Nadir). |
| **Companion Computer** | **Raspberry Pi 5** | كمبيوتر المعالجة على متن الطائرة، يستقبل بث الكاميرا، يسحب داتا الـ MAVLink، ويدير الاتصال مع الـ GCS. |
| **Video/Data Link (Air)** | **Ubiquiti Bullet AC** | ناقل إشارة لاسلكي بقدرة 300+ Mbps تردد 5GHz لنقل الفيديو عالي الدقة والداتا الحية لمسافة 1-2 كم. |
| **GCS Receiver Antenna** | **Ubiquiti LiteBeam AC** | هوائي توجيهي عالي الكسب في المحطة الأرضية لاستقبال ستريم الفيديو بدون تقطيع. |
| **Telemetry Modem** | **RFD900X** | مودم تيليميتري طويل المدى (900MHz) مشفر لنقل بيانات الـ MAVLink ونظام الإيقاف الاضطراري (FTS). |
| **Radio Transmitter** | **Jumper T-14** | جهاز التحكم اليدوي بنظام EdgeTX للتحكم اليدوي ومفتاح أمان الطيران. |
| **Power Distribution** | **KNPDB-02140** | بوردة توزيع الباور لتغذية المحركات والـ BECs. |
| **Motor ESCs** | **T-Motor Flame 60A** | منظمات سرعة المحركات لتحقيق أقصى ثبات أثناء الطيران والهوفر. |

---

## 🚀 البدء السريع (Quickstart)

```bash
# تثبيت الاعتماديات
pip install -r requirements.txt

# تشغيل اختبار استقبال التيليميتري
python src/communication/mavlink_bridge.py --connect udp:127.0.0.1:14550

# تشغيل فحص الـ Geo-referencing التجريبي
python tests/test_georef.py
```
