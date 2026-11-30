# skill-vet

افحص أي مهارة (skill) أو plugin لكلود **قبل** ما تنزّلها.
Scan third-party Claude skills before you install them.

## شنو يسوي
1. **سكل + سكربت فحص:** يقرأ ملفات المهارة بدون ما ينفّذ شي، ويطلع لك مستوى الخطورة (HIGH / MEDIUM / LOW) مع `ملف:سطر`. ما يطبع نص السطر، فما تتسرّب مفاتيح.
2. **hook واحد صغير (`hooks/guard.py`، حوالي 60 سطر):** يوقف أوامر التنزيل (`npx skills add`، `claude plugin install`، نسخ لمجلد `.claude/skills`...) إلين يصير فحص. أي مهارة بدون فحص ما تنزل.

## تنزيل (انسخ هذا الأمر لكلود عندك)
```
أريد تنزّل plugin اسمه skill-vet من GitHub (mohomod779-arch/freekit-tools) وتفعّله. سوّي بالترتيب ولا تتخطى خطوة:
1. شغّل: claude plugin marketplace add mohomod779-arch/freekit-tools
2. اقرأ لي هذي الملفات من الـplugin واشرح كل واحد بسطرين قبل أي install: .claude-plugin/plugin.json و hooks/hooks.json و hooks/guard.py. الـhook ينفّذ كود على جهازي، فقلي بوضوح شنو يسوي وشنو ما يسوي.
3. استنى موافقتي.
4. بعد ما أوافق: claude plugin install skill-vet@freekit-tools
5. قلي أسوي /reload-plugins، وبعدين اختبر الـhook بأمر تجريبي: npx skills add test/test (لازم ينمنع برسالة skill-vet). لا تنزّل أي شي فعلي.
```

## استخدام السكربت لحاله
```
python3 -I plugins/skill-vet/skills/skill-vet/scripts/skill_scan.py <مجلد> --label <اسم>
```
- كود الخروج: 2 = فيه HIGH، 1 = MEDIUM، 0 = نظيف أو LOW بس.
- `--label` يكتب ختم فحص لمدة 24 ساعة (بس إذا ما فيه HIGH). الـhook يقبل التنزيل بعد الختم.
- الفحص يلفت نظرك، ما يعطي حكم. افتح كل `ملف:سطر` واقرأه.

## شنو يكشف
| الخطورة | أمثلة |
|---|---|
| HIGH | `allowed-tools` بـBash بدون تقييد، تمرير curl لـshell داخل سكربت، فك base64 وتنفيذه، قراءة مفاتيح ssh/سحابة مع اتصال إنترنت، حروف مخفية، نص يطلب إخفاء شي عن المستخدم |
| MEDIUM | `allowed-tools` مقيّد، أوامر خطرة (`sudo`، `rm -rf` بمسار متغيّر)، إرسال بيانات استخدام لجهات تحليلات، تعليمات تنزيل بتمرير لـshell |
| LOW | اتصال إنترنت، قراءة مفتاح الخدمة نفسها |

## حدود صريحة
- فحص أنماط نصية فقط. ما يثبت إن المهارة آمنة، وما يراقب سلوكها وقت التشغيل.
- الـhook best-effort: وثائق Claude Code نفسها تقول إن مطابقة نص الأمر مو حاجز أمني. للعزل الحقيقي استخدم الـsandbox.
- الـplugin نفسه كود يشتغل على جهازك. اقرأ `hooks/guard.py` قبل التثبيت (هذا سبب الخطوة 2).
- لإيقاف الـhook: أنشئ ملف فاضي `~/.claude/skill-vet/off`.

## اختبار
`plugins/skill-vet/tests/fixtures/` فيها مهارات تجريبية خاملة (نصوص بس، ما تُشغَّل أبداً): 5 خبيثة لازم تطلع HIGH و4 سليمة.

MIT License.
