---
title: ORBIT CV Command Hub
emoji: 🚁
colorFrom: indigo
colorTo: cyan
sdk: docker
app_port: 7860
pinned: false
---

# ORBIT UAV — Computer Vision Command Hub (ICMTC 2026)

منصة متابعة التعلّم والتنفيذ المتوازي لفريق الـ Computer Vision (7 مهندسين + م. أسماء إبراهيم).

## Environment Secrets (في Settings -> Variables and secrets)
- `DATABASE_URL`: رابط قاعدة بيانات PostgreSQL المجانية من Neon أو Supabase (مثلاً `postgresql://user:pass@host/db?sslmode=require`) عشان كل الفريق يتشارك نفس الداتا وتفضل محفوظة للأبد.
- `ORBIT_HUB_SECRET`: أي نص سري عشوائي لتأمين جلسات تسجيل الدخول.
