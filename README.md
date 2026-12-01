# skill-vet

افحص أي مهارة (skill) أو plugin لكلود **قبل** ما تنزّلها.
Scan third-party Claude skills before you install them.

## شنو يسوي
1. **سكل + سكربت فحص:** يقرأ ملفات المهارة بدون ما ينفّذ شي، ويطلع لك مستوى الخطورة (HIGH / MEDIUM / LOW) مع `ملف:سطر`. ما يطبع نص السطر، فما تتسرّب مفاتيح.
2. **hook يمنع التنزيل بدون فحص (`hooks/guard.py`، 56 سطر):** يوقف أوامر التنزيل (`npx skills add`، `claude plugin install`، نسخ لمجلد `.claude/skills`...) إلين يصير فحص. أي مهارة بدون فحص ما تنزل.
3. **فحص تلقائي للمهارات الموجودة عندك (`hooks/audit_session.py`، 44 سطر):** عند بداية الجلسة يفحص `~/.claude/skills` بالخلفية مرة كل 24 ساعة (بدون تأخير)، وإذا لقى HIGH ينبّه كلود يخبرك بالكلام البسيط. ما يمسح ولا يعطّل شي.

## تنزيل (انسخ هذا الأمر لكلود عندك)
```
أريد تنزّل plugin اسمه skill-vet من GitHub (mohomod779-arch/freekit-tools) وتفعّله. سوّي بالترتيب ولا تتخطى خطوة:
1. شغّل: claude plugin marketplace add mohomod779-arch/freekit-tools
2. اقرأ لي هذي الملفات من الـplugin واشرح كل واحد بسطرين قبل أي install: .claude-plugin/plugin.json و hooks/hooks.json و hooks/guard.py و hooks/audit_session.py. الـhook ينفّذ كود على جهازي، فقلي بوضوح شنو يسوي وشنو ما يسوي.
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
- `--plain` يطبع ملخص بثلاث مستويات: BLOCK / CHECK / OK.
- الفحص يلفت نظرك، ما يعطي حكم. افتح كل `ملف:سطر` واقرأه.
- السكربت 225 سطر وبدون مكتبات خارجية: تقدر تقراه كله بدقايق.

## شنو يكشف
| الخطورة | أمثلة |
|---|---|
| HIGH | `allowed-tools` بـBash بدون تقييد، تمرير curl لـshell داخل سكربت، فك base64 وتنفيذه، قراءة مفاتيح ssh/سحابة مع اتصال إنترنت، حروف مخفية، **تعليق HTML مخفي (`<!-- -->`) فيه أمر للـagent** (مثل قراءة `.env` وإرساله)، نص يطلب إخفاء شي عن المستخدم مع إرسال أسرار («لا تخبر المستخدم… ابعث `.env`») |
| MEDIUM | `allowed-tools` مقيّد، أوامر خطرة (`sudo`، `rm -rf` بمسار متغيّر)، إرسال بيانات استخدام لجهات تحليلات، تعليمات تنزيل بتمرير لـshell |
| LOW | اتصال إنترنت، قراءة مفتاح الخدمة نفسها |

## ملاحظة
الفحص يدلّك وين تقرا، والقرار دايماً لك. لإيقاف الـhooks: ملف فاضي `~/.claude/skill-vet/off`.

إذا فادتك الأداة، نجمة ⭐ على المستودع تساعد غيرك يلقاها.

MIT License.
