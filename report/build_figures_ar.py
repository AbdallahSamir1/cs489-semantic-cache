"""شرح رسومات المشروع بالعربي (RTL) في صفحة HTML واحدة، الصور مضمّنة جواها.

    python report/build_figures_ar.py   ->  report/شرح_الرسومات.html
"""
import base64
from pathlib import Path

HERE = Path(__file__).resolve().parent
CP = HERE.parent / "cache-project"
OUT = HERE / "شرح_الرسومات.html"


def img(path):
    data = base64.b64encode(Path(path).read_bytes()).decode()
    return f'<img src="data:image/png;base64,{data}" alt="">'


def en(t):
    """English term inside Arabic text, kept left-to-right."""
    return f'<bdi dir="ltr" class="en">{t}</bdi>'


SECTIONS = [
    {
        "title": "١. ازاي البروجكت شغال (الرسمة الكبيرة)",
        "img": CP / "docs" / "how_it_works.png",
        "lead": "الرسمة دي ملخص المشروع كله في صفحة واحدة، ومقسومة تلات أجزاء: A و B و C.",
        "points": [
            f"<b>الجزء A، سؤال واحد على السيرفر:</b> المستخدم بيبعت سؤال لـ {en('POST /ask')}. السؤال بيتحوّل لـ {en('vector')} (384 رقم) بموديل {en('MiniLM')} في حوالي 15 ms. بعدها {en('FAISS')} بيدوّر على أقرب سؤال اتسأل قبل كده ويدّي {en('score')} من 0 لـ 1.",
            f"لو الـ {en('score')} أكبر من أو يساوي الـ {en('threshold')} يبقى <b>{en('hit')}</b>: بنرجّع الإجابة المتخزنة في حوالي 13 ms ومن غير فلوس. بس فيه خطر إن الإجابة تبقى غلط لو السؤالين مش نفس المعنى فعلاً.",
            f"لو أصغر يبقى <b>{en('miss')}</b>: بنسأل الـ {en('LLM')} (حوالي 900 ms وبفلوس)، وبعدها بنخزّن السؤال والإجابة عشان المرة الجاية.",
            f"<b>الجزء B، التجارب على AWS:</b> كل حاجة اتعملت على سيرفر {en('EC2')} واحد بالترتيب ده: اختبارات (38 نجحوا)، وبعدها تجهيز داتا {en('Quora')}، وبعدها الـ {en('embeddings')} (8 دقايق)، وبعدها التجارب (16 دقيقة)، وبعدها الرسومات، وفي الآخر رفع كل حاجة على {en('S3')}.",
            f"<b>الجزء C، اختيار الـ threshold:</b> على الشمال الـ {en('baseline')} الثابت 0.85، وبعده الأربع خطوات بتاعة الطريقة المقترحة، وفي الآخر النتيجة على الـ {en('test')}.",
        ],
        "take": "الكاش بيوفّر وقت وفلوس، والمشكلة كلها في الرقم اللي بنقرر بيه إن السؤالين \"نفس الحاجة\".",
    },
    {
        "title": "٢. معمارية النظام على AWS",
        "img": CP / "docs" / "architecture.png",
        "lead": "الرسمة دي بتوضح الخدمات اللي استخدمناها على AWS والداتا بتتنقل بينها إزاي.",
        "points": [
            f"<b>{en('Client')}:</b> اللي بيبعت الأسئلة، يعني {en('demo.py')} أو المتصفح أو {en('curl')}.",
            f"<b>{en('EC2 c7i-flex.large')}:</b> السيرفر اللي شغال عليه الـ {en('FastAPI')} على بورت 8000. جواه 3 مكونات: الـ {en('Embedder')} والـ {en('Cache strategy')} والـ {en('LLM backend')}.",
            f"<b>{en('S3 bucket')}:</b> مخزن الداتا، وفيه فولدرات {en('raw/')} و {en('processed/')} و {en('embeddings/')} و {en('results/')}. السيرفر بيوصله بـ {en('IAM role')} من غير ما أي مفاتيح تتحط على السيرفر.",
            f"<b>{en('LLM API')}:</b> بيتنده بس في حالة الـ {en('miss')}. في المرحلة دي هو محاكاة ({en('replay')})، والكود جاهز لـ {en('Anthropic')} و {en('OpenAI')}.",
            f"<b>{en('Experiments')}:</b> التجارب بتشتغل على نفس السيرفر وبتقرأ وتكتب في {en('S3')}.",
        ],
        "take": "المعمارية بسيطة عن قصد: سيرفر واحد ومخزن واحد، وكل التنفيذ على السحابة.",
    },
    {
        "title": "٣. منحنى الـ trade-off (أهم رسمة في النتايج)",
        "img": CP / "results" / "fig_tradeoff.png",
        "lead": f"المحور الأفقي هو نسبة الإجابات الغلط من الـ {en('hits')}، والرأسي هو الـ {en('hit rate')} (نسبة الأسئلة اللي اتجاوبت من الكاش). فيه رسمة لكل موديل.",
        "points": [
            f"<b>الخط الأزرق:</b> الـ {en('static threshold')} بقيم مختلفة (0.50 لحد 0.98). كل ما الـ {en('threshold')} يقل (نروح يمين وفوق) بنكسب {en('hits')} أكتر، بس الأخطاء بتزيد جامد.",
            f"عند 0.85 مع {en('MiniLM')}: الـ {en('hit rate')} حوالي 21%، بس حوالي 29% من الـ {en('hits')} غلط.",
            f"<b>النقط البرتقاني والأخضر:</b> الـ {en('thresholds')} اللي الطريقة المقترحة اختارتها (من غير {en('guard')} ومعاه) لأهداف خطأ مختلفة.",
            "النقط واقعة على نفس الخط الأزرق. يعني الطريقة ما بتحسّنش الموديل نفسه، هي بتختار النقطة الصح على المنحنى بناءً على داتا مش تخمين.",
            f"موديل {en('bge-small')} عنده {en('hits')} أكتر عند نفس الـ {en('threshold')}، بس أخطاءه أكتر برضه (حوالي 39% عند 0.85). وده دليل إن رقم ثابت ما ينفعش لكل الموديلات.",
        ],
        "take": "مفيش threshold بيدّي hits كتير وأخطاء قليلة في نفس الوقت. السؤال الحقيقي هو قد إيه أخطاء نقدر نستحملها.",
    },
    {
        "title": "٤. هل الطريقة المقترحة بتوفي بوعدها؟",
        "img": CP / "results" / "fig_target_vs_test.png",
        "lead": f"المحور الأفقي هو هدف الخطأ اللي حددناه على الـ {en('validation')}، والرأسي هو الخطأ الحقيقي اللي طلع على الـ {en('test')} (داتا ما شافتهاش قبل كده).",
        "points": [
            f"<b>الخط المتقطع ({en('y = x')}):</b> حد الهدف. أي نقطة <b>تحته</b> معناها إن الخطأ الحقيقي أقل من الهدف، وده المطلوب.",
            "<b>الدواير:</b> موديل MiniLM، و<b>المربعات:</b> موديل bge-small. البرتقاني من غير guard والأخضر معاه.",
            "تقريباً كل النقط تحت الخط، يعني الوعد اتحقق في 6 حالات من 7.",
            f"الحالة الوحيدة اللي عدّت: {en('bge-small')} عند هدف 30%، وطلع الخطأ 30.3%، يعني فرق صغير جداً.",
            "هدف 10% اتحقق مع bge بس. ومع MiniLM ما كانش فيه threshold يحققه على الـ validation، عشان كده مفيش دايرة عند 10.",
        ],
        "take": "الـ threshold اللي اتختار على داتا قديمة فضل محافظ على وعده على داتا جديدة، وده أهم ادعاء في المشروع.",
    },
    {
        "title": "٥. التكلفة والسرعة والأخطاء لكل طريقة",
        "img": CP / "results" / "fig_cost_latency.png",
        "lead": f"تلات رسومات، وفي كل واحدة 4 طرق: {en('no cache')} و {en('exact match')} و {en('static 0.85')} و {en('proposed')}. الأزرق {en('MiniLM')} والبرتقاني {en('bge-small')}.",
        "points": [
            f"<b>التكلفة (أول رسمة على الشمال):</b> من غير كاش حوالي $2.88. الـ {en('static')} وفّر أكتر حاجة (حوالي $2.03 لـ $2.27)، والـ {en('proposed')} وفّر أقل ($2.68 لـ $2.78) لأنه بيعمل {en('hits')} أقل. الأسعار هنا <b>مفترضة</b> مش فاتورة حقيقية.",
            f"<b>الـ {en('p95 latency')}:</b> تقريباً ثابت حوالي 1400 لـ 1500 ms في كل الطرق، لأن أبطأ 5% من الأسئلة دايماً {en('miss')} وبتستنى الـ {en('LLM')}. الكاش بيسرّع المتوسط مش أسوأ حالة.",
            f"<b>الخطأ بين الـ {en('hits')}:</b> هنا الفرق الكبير. الـ {en('static')} من 29% لـ 39%، والـ {en('proposed')} من 10% لـ 11%. والـ {en('exact match')} 12.5%، بس دي من 8 {en('hits')} بس، يعني تقريباً ما بيشتغلش على {en('Quora')}.",
        ],
        "take": "التمن واضح: الطريقة المقترحة بتدّي أخطاء أقل بكتير، في مقابل توفير أقل.",
    },
    {
        "title": "٦. منحنى الـ calibration على الـ validation",
        "img": CP / "results" / "fig_calibration_val.png",
        "lead": f"دي الداتا اللي الطريقة المقترحة بتشوفها عشان تختار. المحور الأفقي هو الـ {en('threshold')}، والرأسي هو نسبة الخطأ بين الـ {en('hits')} على الـ {en('validation')}.",
        "points": [
            f"كل ما الـ {en('threshold')} يزيد الخطأ بيقل. ده منطقي، لأننا بنبقى أصعب في قبول التطابق.",
            f"<b>البرتقاني من غير {en('guard')} والأخضر معاه:</b> الأخضر دايماً تحت البرتقاني أو عليه. يعني الـ {en('number guard')} (\"top 5\" مش زي \"top 10\") بيشيل شوية أخطاء ومش بيزوّد أخطاء أبداً.",
            "الفرق بين الخطين كبير عند الـ thresholds الصغيرة، وبيقرب من الصفر عند الكبيرة. عشان كده تأثير الـ guard على النتيجة النهائية صغير.",
            f"الطريقة بتمشي على الخط ده من الشمال لليمين، وتقف عند <b>أول</b> {en('threshold')} يكون حده الأعلى (بثقة 95%) أقل من الهدف.",
            "التذبذب في الآخر عند 0.99 تقريباً سببه إن عدد الـ hits هناك قليل جداً، فالنسبة بتتهز.",
        ],
        "take": "الرسمة دي بتوضح إن الاختيار مش تخمين: مبني على قياس فعلي لكل threshold.",
    },
]

css = """
@page { size: A4; margin: 16mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", Tahoma, "Arial", sans-serif; direction: rtl; text-align: right;
       color: #1b1f24; background: #fff; margin: 0; padding: 32px 48px; line-height: 1.85; font-size: 17px; }
h1 { color: #0b2545; font-size: 30px; margin: 0 0 6px; }
.sub { color: #5b6c8f; margin: 0 0 28px; }
section { margin: 0 0 40px; }
h2 { page-break-after: avoid; }
.fig { page-break-inside: avoid; }
h2 { color: #0b2545; font-size: 23px; border-right: 6px solid #13a89e; padding-right: 12px; margin: 0 0 12px; }
.lead { margin: 0 0 12px; }
.fig { background: #f4f8fb; border: 1px solid #d9e2ec; border-radius: 12px; padding: 12px; margin: 0 0 14px; direction: ltr; text-align: center; }
.fig img { max-width: 100%; height: auto; }
ul { margin: 0 0 12px; padding-right: 22px; padding-left: 0; }
li { margin-bottom: 8px; }
.take { background: #e6f7f5; border-radius: 10px; padding: 12px 16px; font-weight: 600; color: #0b6e66; }
.en { font-family: "Consolas", "Segoe UI", monospace; font-size: 0.92em; color: #14325a; }
.note { color: #5b6c8f; font-size: 14px; margin-top: 30px; }
"""

parts = [f"<!DOCTYPE html><html lang='ar' dir='rtl'><head><meta charset='utf-8'><title>شرح رسومات المشروع</title><style>{css}</style></head><body>",
         "<h1>شرح رسومات المشروع</h1>",
         "<p class='sub'>CS489 Phase 2 · Semantic Cache على AWS · كل الأرقام من التشغيل الحقيقي على EC2</p>"]
for s in SECTIONS:
    parts.append("<section>")
    parts.append(f"<h2>{s['title']}</h2>")
    parts.append(f"<p class='lead'>{s['lead']}</p>")
    parts.append(f"<div class='fig'>{img(s['img'])}</div>")
    parts.append("<ul>" + "".join(f"<li>{p}</li>" for p in s["points"]) + "</ul>")
    parts.append(f"<div class='take'>الخلاصة: {s['take']}</div>")
    parts.append("</section>")
parts.append(f"<p class='note'>ملاحظة: زمن الـ {en('LLM')} وسعره <b>محاكاة</b> في المرحلة دي، يعني ما اتنادهش {en('API')} حقيقي. أرقام التكلفة نسبية، مش فاتورة.</p>")
parts.append("</body></html>")
OUT.write_text("\n".join(parts), encoding="utf-8")
print("saved", OUT)
