# 04 - بروتوكول التعاون والتنسيق بين التخصصات (Inter-Team Integration)
**ORBIT UAV Team (19 Members) | Interface Control Document (ICD)**

---

## 1. مصفوفة المسؤوليات والواجهات (Interface Matrix)

| الفريق الشريك | مدخلات تيم الـ CV له | مخرجاته لتيم الـ CV | وسيلة الاتصال / البروتوكول |
| :--- | :--- | :--- | :--- |
| **Autonomous (2 أفراد)** | • إحداثيات العلم المستهدف $(Lat, Lon)$<br>• إشارة جاهزية الرؤية (Vision Ready)<br>• عرض كادر الرؤية (Footprint Width) | • مسار المسح الشبكي (Grid Waypoints)<br>• وضع الطيران الحالي (Mission State)<br>• إشارة التحليق الثابت (Hover Reached) | MAVLink (GUIDED Mode) / ROS2 Topics |
| **Embedded (3 أفراد)** | • أمر تفعيل سيرفو الإسقاط (Drop Trigger)<br>• متطلبات تعريفات الكاميرا (Video Pipeline) | • اتصال تسلسلي مستقر (UART Port)<br>• قراءة التيليميتري الحية بسرعة $20\text{ Hz}$<br>• ميكانيزم قفل السيرفو للـ Payload | MAVLink عبر `/dev/ttyAMA0` أو USB Serial |
| **Mechanical (3 أفراد)** | • أبعاد كاميرا Siyi A8 Mini ووزنها ($148\text{ g}$)<br>• متطلبات مجال الرؤية العمودي الكامل ($90^\circ$ Nadir) | • حامل كاميرا معزول ضد الاهتزازات (Anti-vibration mount)<br>• فتحة تصوير سفلية خالية من أرجل الهبوط والمراوح | CAD Model (STEP/STL) & 3D Printing |
| **Control & Power (3 أفراد)** | • أقصى استهلاك طاقة للـ Raspberry Pi 5 ($5\text{V} / 5\text{A}$)<br>• استهلاك كاميرا Siyi A8 Mini ($12\text{V} / 1\text{A}$) | • مخرج باور منظم ومنفصل (Dedicated BEC)<br>• ضبط اتزان الطيران لتفادي التذبذب (Tuning) | أسلاك معزولة ضد التداخل الكهرومغناطيسي |

---

## 2. بروتوكول تبادل البيانات مع تيم الـ Autonomous بالتفصيل

### تسلسل خطوات المهمة الثانية (Mission 2 State Machine):
1. **مرحلة الإقلاع والمسح (Survey Phase):**
   * تيم الـ Autonomous يرسل الطائرة لمسار شبكي يغطي النقاط (WP1 إلى WP4) على ارتفاع ثابت $60\text{ m}$.
   * تيم الـ CV يقوم بتسجيل وتشغيل كود الكشف لحظياً.
2. **مرحلة رصد الهدف (Target Lock Phase):**
   * كود الـ CV يكتشف الأعلام ويحسب إحداثيات كل علم.
   * بمجرد التأكد من العلم المستهدف، يرسل كود الـ CV أمر تغيير وجهة الطيران:
     `SET_POSITION_TARGET_GLOBAL_INT` متضمناً $(Lat, Lon, Alt=50\text{m})$.
3. **مرحلة الوصول والإسقاط (Airdrop Phase):**
   * عند وصول الطائرة فوق الهدف بثبات (Within 2m tolerance):
   * كود الـ CV أو الـ Autonomous يرسل أمر فتح السيرفو:
     `MAV_CMD_DO_SET_SERVO` لتحرير المركبة الأرضية لتسقط بدقة.
4. **مرحلة العودة (Return to Launch - RTL):**
   * تعود الطائرة ذاتياً لنقطة البداية وتهبط أوتوماتيكياً بالكامل لحصد نقاط الأوتونومي الكاملة.

---

## 3. معايير القبول ومراجعة المراحل (Gate Review & Acceptance Criteria)
وفقاً لمبدأ الفريق: *"Every stage is judged the same four ways: Learning outcome, Engineering deliverable, Acceptance criteria, Gate review"*:

* **معيار قبول تدريب الموديل (Model Acceptance):**
  * دقة ماب $\text{mAP@0.5} \ge 90\%$ على داتاسيت الاختبار للأعلام.
  * زمن معالجة الفريم $\le 40\text{ ms}$ (أي أكثر من $25\text{ FPS}$).
* **معيار قبول حساب الإحداثيات (Geo-ref Acceptance):**
  * خطأ حساب الموقع في المحاكاة (Simulation) أقل من $5\text{ أمتار}$.
  * خطأ حساب الموقع في التجارب الميدانية الفعلية أقل من $15\text{ متراً}$.
* **معيار الجاهزية للطيران (Flight Gate Review):**
  * تجربة أرضية كاملة (Ground Hardware-in-the-Loop) بدون أي تعليق في بث الفيديو أو اتصال الـ MAVLink لمدة لا تقل عن 20 دقيقة متواصلة.
