"use strict";
/* Interface language: English or Urdu (right to left). Strings are looked up by their English text;
   anything without a translation stays in English. Deck content (titles, slides) is never translated here. */
const UR = {
  // themes gallery, videos (round 11)
  "Themes": "تھیمز", "Gallery": "گیلری", "Describe it": "بیان کریں", "Build your own": "اپنی بنائیں", "Saved": "محفوظ",
  "Browse all templates": "تمام ڈیزائن ٹیمپلیٹس دیکھیں", "Design template": "ڈیزائن ٹیمپلیٹ", "Use this theme": "یہ تھیم لگائیں", "Selected": "منتخب",
  "All": "سب", "Light": "روشن", "Dark": "گہری", "Any style": "کوئی بھی انداز", "Any font": "کوئی بھی فونٹ",
  "All colours": "تمام رنگ", "Show more": "مزید دکھائیں", "Find themes": "تھیمز ڈھونڈیں", "Colours": "رنگ", "Main": "مین",
  "Accent": "نمایاں رنگ", "From my logo": "میرے لوگو سے", "Mode": "انداز", "Fonts": "فونٹس", "Slide style": "سلائیڈ کا انداز",
  "Background": "پس منظر", "Solid": "سادہ", "Gradient": "گریڈیئنٹ", "Glow": "روشنی", "Cards": "کارڈز", "Soft": "نرم",
  "Outline": "خاکہ", "Shadow": "سایہ", "Tint": "ہلکا رنگ", "Try your own title": "اپنا عنوان لکھ کر دیکھیں",
  "Text colours are adjusted for you so every slide stays easy to read.": "متن کے رنگ خود ٹھیک کیے جاتے ہیں تاکہ ہر سلائیڈ آسانی سے پڑھی جائے۔",
  "Ready themes, or build your own.": "تیار تھیمز، یا اپنی بنائیں۔",
  "{a} ready themes, or build your own from {b} combinations.": "{a} تیار تھیمز، یا {b} امتزاج میں سے اپنی بنائیں۔",
  "{n} themes": "{n} تھیمز", "No themes match. Try fewer filters or other words.": "کوئی تھیم نہیں ملی۔ کم فلٹر یا دوسرے الفاظ آزمائیں۔",
  "Tap the heart on any theme to keep it here.": "کسی بھی تھیم پر دل دبائیں تاکہ وہ یہاں محفوظ رہے۔",
  "Used lately": "حال ہی میں استعمال", "Save theme": "تھیم محفوظ کریں", "Remove from saved": "محفوظ سے ہٹائیں",
  "Removed from saved themes": "محفوظ تھیمز سے ہٹا دی گئی", "Saved. Find it under Saved.": "محفوظ ہو گئی۔ \"محفوظ\" میں دیکھیں۔",
  "Colours taken from your picture.": "رنگ آپ کی تصویر سے لیے گئے۔", "My theme": "میری تھیم", "Custom theme": "اپنی تھیم",
  "Browse all themes…": "تمام تھیمز دیکھیں…", "Theme set: {n}": "تھیم لگ گئی: {n}", "Browse all templates…": "تمام ٹیمپلیٹس دیکھیں…", "Template set: {n}": "ٹیمپلیٹ لگ گیا: {n}", "Pick a template": "ٹیمپلیٹ چنیں", "This is a quick sketch. Your download has the full template design. Install LibreOffice on the server to see the real slides here.": "یہ صرف ایک خاکہ ہے۔ ڈاؤن لوڈ میں پورا ٹیمپلیٹ ڈیزائن ہے۔ اصل سلائیڈز یہاں دیکھنے کے لیے سرور پر LibreOffice انسٹال کریں۔", "Tap the heart on any template to keep it here.": "کسی ٹیمپلیٹ کا دل دبائیں تاکہ وہ یہاں رہے۔", "A template picked for your topic": "آپ کے موضوع کے لیے چنا گیا ٹیمپلیٹ",
  "Templates": "ٹیمپلیٹس", "Colour styles": "رنگوں کے انداز", "Use this template": "یہ ٹیمپلیٹ لگائیں",
  "Art templates": "آرٹ ٹیمپلیٹس", "Clean templates": "سادہ ٹیمپلیٹس", "{n} templates": "{n} ٹیمپلیٹس",
  "{n} colour styles": "{n} رنگوں کے انداز", "Nothing matches. Try fewer filters or other words.": "کچھ نہیں ملا۔ کم فلٹر یا دوسرے الفاظ آزمائیں۔",
  "Designed templates. Each one has its own cover, agenda, section and photo slides.": "ڈیزائن کیے ہوئے ٹیمپلیٹس۔ ہر ایک کا اپنا کور، ایجنڈا، سیکشن اور تصویری سلائیڈز ہیں۔",
  "Drawn artwork on every slide: spheres, light trails, waves, glass, grids": "ہر سلائیڈ پر بنا ہوا آرٹ: گولے، روشنی کی لکیریں، لہریں، شیشہ، گرڈ",
  "Calm, type-led designs for reports and business": "رپورٹس اور کاروبار کے لیے پُرسکون ڈیزائن",
  "{a} colour styles for simple decks, or build your own from {b} combinations.": "سادہ پریزنٹیشنز کے لیے {a} رنگوں کے انداز، یا {b} ملاپ سے اپنا بنائیں۔",
  "Search: neon, glass, waves, corporate, dark…": "تلاش: نیون، شیشہ، لہریں، کارپوریٹ، گہرا…",
  "Side bar": "سائیڈ پٹی", "Top band": "اوپر پٹی", "Corner": "کونا", "Minimal": "سادہ", "Frame": "فریم", "Underline": "نیچے لکیر",
  "Soft shapes": "نرم شکلیں", "Dots": "نقطے", "Edge panel": "کنارے کی پٹی", "Stripes": "دھاریاں",
  "blue": "نیلا", "teal": "فیروزی", "green": "سبز", "yellow": "پیلا", "orange": "نارنجی", "red": "سرخ", "pink": "گلابی",
  "purple": "جامنی", "brown": "بھورا", "neutral": "سادہ رنگ",
  "Short video clips": "مختصر ویڈیو کلپس", "Free stock clips on a few picture slides. They play in PowerPoint.": "چند تصویری سلائیڈز پر مفت ویڈیو کلپس۔ یہ پاور پوائنٹ میں چلتے ہیں۔",
  "Free-to-use photos from Openverse, Wikimedia Commons and more, credited for you": "Openverse، Wikimedia Commons وغیرہ سے مفت تصاویر، حوالے کے ساتھ",
  "Video clip": "ویڈیو کلپ", "Free stock clips from Pexels and Pixabay. The clip plays when you click it in PowerPoint.": "Pexels اور Pixabay سے مفت کلپس۔ پاور پوائنٹ میں کلک کرنے پر چلتا ہے۔",
  "Finding a free-to-use video clip…": "مفت ویڈیو کلپ ڈھونڈ رہے ہیں…", "Removing the video clip…": "ویڈیو کلپ ہٹا رہے ہیں…",
  "Video clip by {c}, {l}.": "ویڈیو کلپ: {c}، {l}۔", "Search, e.g. city traffic": "تلاش کریں، مثلاً شہر کی ٹریفک",
  "Credited in the deck.": "پریزنٹیشن میں حوالہ دیا گیا ہے۔",
  "Real PowerPoint decks,": "اصل پاور پوائنٹ پریزنٹیشنز،", "written for you.": "آپ کے لیے لکھی ہوئی۔", "Make the deck": "پریزنٹیشن بنائیں", "Rewrite": "دوبارہ لکھیں",
  "Auto": "خودکار", "Fits your topic": "موضوع کے مطابق", "A theme picked for your topic": "آپ کے موضوع کے لیے چنی گئی تھیم",
  "A bakery gets warm colours, a lesson gets a classroom look, a bank pitch gets calm blues. Change it any time in the editor.": "بیکری کو گرم رنگ، سبق کو کلاس روم جیسا انداز، اور بینک کی پیشکش کو پُرسکون نیلے رنگ ملتے ہیں۔ ایڈیٹر میں کبھی بھی بدل سکتے ہیں۔",
  "Auto: fits your topic": "خودکار: موضوع کے مطابق",
  "Change look": "انداز بدلیں", "Try another look for this layout": "اس ترتیب کا کوئی اور انداز آزمائیں", "Look {a} of {b}": "انداز {a} از {b}",
  // app bar and navigation
  "Create": "بنائیں", "My decks": "میری پریزنٹیشنز", "Pricing": "قیمتیں", "Account": "اکاؤنٹ", "Log in": "لاگ اِن", "Log out": "لاگ آؤٹ",
  "Your plan and usage": "آپ کا پلان اور استعمال", "Switch light or dark mode": "روشن یا گہرا انداز", "Free": "مفت", "Pro": "پرو", "Max": "میکس",
  "Main": "مین", "Back": "واپس", "Back to my decks": "میری پریزنٹیشنز پر واپس",
  // create
  "Describe your topic or drop in a PDF, Word or PowerPoint file. You get a real, editable deck with speaker notes, in English, اردو or Roman Urdu.":
    "اپنا موضوع لکھیں یا PDF، ورڈ یا پاور پوائنٹ فائل ڈالیں۔ آپ کو بولنے کے نوٹس کے ساتھ ایک اصل، قابلِ ترمیم پریزنٹیشن ملے گی، انگریزی، اردو یا رومن اردو میں۔",
  "What is your presentation about?": "آپ کی پریزنٹیشن کس بارے میں ہے؟",
  "What is your presentation about? For example: A pitch for a home bakery in Lahore, for small investors": "آپ کی پریزنٹیشن کس بارے میں ہے؟ مثلاً: لاہور میں گھریلو بیکری کا منصوبہ، چھوٹے سرمایہ کاروں کے لیے",
  "Optional: what should the deck focus on? For example: a 10-minute summary for my class": "اختیاری: پریزنٹیشن کس بات پر زور دے؟ مثلاً: کلاس کے لیے 10 منٹ کا خلاصہ",
  "Upload a file": "فائل اپ لوڈ کریں", "Remove file": "فائل ہٹائیں", "Try": "آزمائیں",
  "Slides": "سلائیڈز", "Fewer slides": "کم سلائیڈز", "More slides": "زیادہ سلائیڈز", "Language": "زبان", "Tone": "انداز", "Text per slide": "ہر سلائیڈ پر متن",
  "Professional": "پیشہ ورانہ", "Friendly": "دوستانہ", "Academic": "تعلیمی", "Persuasive (pitch)": "قائل کرنے والا (پِچ)", "Simple (for students)": "آسان (طلبہ کے لیے)",
  "Brief": "مختصر", "Normal": "عام", "Detailed": "تفصیلی", "Audience": "سامعین", "(optional)": "(اختیاری)",
  "Investors, class 10 students, shop owners…": "سرمایہ کار، دسویں جماعت کے طلبہ، دکاندار…",
  "Photos and icons": "تصاویر اور آئیکن", "Free-to-use photos with credits, and matching icons": "مفت استعمال ہونے والی تصاویر، کریڈٹ کے ساتھ، اور موزوں آئیکن",
  "Review outline first": "پہلے خاکہ دیکھیں", "Generate deck": "پریزنٹیشن بنائیں", "Make the deck": "پریزنٹیشن بنائیں", "Planning…": "منصوبہ بن رہا ہے…",
  "Theme": "تھیم", "Themes": "تھیمز", "Every slide is real PowerPoint: text, charts and tables you can edit.": "ہر سلائیڈ اصل پاور پوائنٹ ہے: متن، چارٹ اور ٹیبل جنہیں آپ بدل سکتے ہیں۔",
  "Drop your file to make slides from it": "سلائیڈز بنانے کے لیے فائل یہاں چھوڑیں",
  "Describe your topic or upload a file first.": "پہلے اپنا موضوع لکھیں یا فائل اپ لوڈ کریں۔",
  // outline
  "Review your outline": "اپنا خاکہ دیکھیں", "Rename, reorder, change layouts or remove slides. The AI writes the slides from this plan.": "عنوان بدلیں، ترتیب بدلیں، لے آؤٹ بدلیں یا سلائیڈز ہٹائیں۔ AI اسی منصوبے سے سلائیڈز لکھے گا۔",
  "Deck title": "پریزنٹیشن کا عنوان", "Add a slide": "سلائیڈ شامل کریں", "Summary": "خلاصہ", "Write the slides": "سلائیڈز لکھیں",
  "Move up": "اوپر", "Move down": "نیچے", "Remove slide": "سلائیڈ ہٹائیں", "Drag to reorder": "ترتیب بدلنے کے لیے کھینچیں",
  "A deck needs at least 3 slides.": "پریزنٹیشن میں کم از کم 3 سلائیڈز ہونی چاہئیں۔",
  // progress
  "Working": "کام جاری ہے", "Making your deck": "آپ کی پریزنٹیشن بن رہی ہے", "Writing your slides": "آپ کی سلائیڈز لکھی جا رہی ہیں", "Starting…": "شروع ہو رہا ہے…",
  "Planning the outline": "خاکہ بن رہا ہے", "Writing slides": "سلائیڈز لکھی جا رہی ہیں", "Finding images": "تصاویر تلاش ہو رہی ہیں",
  "Building the PowerPoint file": "پاور پوائنٹ فائل بن رہی ہے", "Drawing slide previews": "سلائیڈز کی تصویریں بن رہی ہیں", "Translating": "ترجمہ ہو رہا ہے",
  // editor
  "Deck editor": "پریزنٹیشن ایڈیٹر", "Undo": "واپس کریں", "Redo": "دوبارہ کریں", "Undo (Ctrl+Z)": "واپس کریں (Ctrl+Z)", "Redo (Ctrl+Shift+Z)": "دوبارہ کریں (Ctrl+Shift+Z)",
  "Share": "شیئر", "Present": "پیش کریں", "Download": "ڈاؤن لوڈ", "PowerPoint (.pptx)": "پاور پوائنٹ (.pptx)", "PDF": "PDF",
  "PowerPoint files also open in Google Slides and Keynote.": "پاور پوائنٹ فائلیں گوگل سلائیڈز اور کی نوٹ میں بھی کھلتی ہیں۔",
  "Move slide up": "سلائیڈ اوپر کریں", "Move slide down": "سلائیڈ نیچے کریں", "Duplicate slide": "سلائیڈ کی نقل بنائیں", "Duplicate": "نقل", "Delete slide": "سلائیڈ حذف کریں", "Delete": "حذف کریں",
  "Updating preview": "تصویر تازہ ہو رہی ہے", "Speaker notes": "بولنے کے نوٹس", "What you'll say on this slide": "اس سلائیڈ پر آپ کیا کہیں گے",
  "Slide settings": "سلائیڈ کی ترتیبات", "Edit": "ترمیم", "AI": "AI", "Picture": "تصویر", "Check": "جانچ", "Layout": "لے آؤٹ", "Title": "عنوان",
  "Change this slide": "یہ سلائیڈ بدلیں", "Or type your own instruction": "یا اپنی ہدایت لکھیں", "Apply": "لاگو کریں",
  "Add a slide after this one": "اس کے بعد سلائیڈ شامل کریں", "What should it cover?": "اس میں کیا ہو؟", "Add slide": "سلائیڈ شامل کریں",
  "Copy the deck in another language": "پریزنٹیشن کی دوسری زبان میں نقل", "Copy": "کاپی",
  "Layouts, photos and chart numbers stay the same. Uses one deck from your month.": "لے آؤٹ، تصاویر اور چارٹ کے اعداد وہی رہیں گے۔ مہینے کی ایک پریزنٹیشن استعمال ہوگی۔",
  "Free-to-use photos": "مفت تصاویر", "Search, e.g. rooftop solar": "تلاش کریں، مثلاً چھت پر سولر", "Search photos": "تصاویر تلاش کریں",
  "Only photos that allow business use: CC0, public domain and CC BY (credited for you).": "صرف وہ تصاویر جو کاروباری استعمال کی اجازت دیتی ہیں: CC0، پبلک ڈومین اور CC BY (کریڈٹ خود لگ جاتا ہے)۔",
  "Your own picture": "اپنی تصویر", "Upload": "اپ لوڈ", "Remove": "ہٹائیں", "This slide has no picture.": "اس سلائیڈ پر کوئی تصویر نہیں۔", "Your own picture.": "آپ کی اپنی تصویر۔",
  "Deck check": "پریزنٹیشن کی جانچ", "Check again": "دوبارہ جانچیں", "Ready to present": "پیش کرنے کے لیے تیار",
  "Looks for slides with too much text, small text, empty space or missing notes.": "بہت زیادہ متن، چھوٹا متن، خالی جگہ یا غائب نوٹس والی سلائیڈز ڈھونڈتا ہے۔",
  "No problems found on any slide.": "کسی سلائیڈ میں کوئی مسئلہ نہیں ملا۔", "New slide": "نئی سلائیڈ",
  "Saved": "محفوظ", "Unsaved changes": "تبدیلیاں محفوظ نہیں", "Saving…": "محفوظ ہو رہا ہے…", "Not saved": "محفوظ نہیں ہوا",
  "Subtitle": "ذیلی عنوان", "Caption": "کیپشن", "Supporting line": "معاون جملہ", "Points": "نکات", "Points beside the chart": "چارٹ کے ساتھ نکات", "One per line.": "ہر سطر پر ایک۔",
  "Left heading": "بائیں سرخی", "Left points": "بائیں نکات", "Right heading": "دائیں سرخی", "Right points": "دائیں نکات", "Quote": "اقتباس", "Who said it": "کس نے کہا",
  "Table": "ٹیبل", "One row per line, cells split by |. The first row is the header.": "ہر سطر ایک قطار، خانے | سے الگ۔ پہلی قطار سرخی ہے۔",
  "Chart type": "چارٹ کی قسم", "Data": "ڈیٹا", "One per line: label | number": "ہر سطر پر: نام | عدد", "Where the numbers come from": "اعداد کہاں سے آئے",
  "Shown under the chart. Leave empty and it says the figures are illustrative.": "چارٹ کے نیچے دکھایا جاتا ہے۔ خالی چھوڑیں تو لکھا ہوگا کہ اعداد مثالی ہیں۔",
  "Numbers": "اعداد", "Events": "واقعات", "Steps": "مراحل", "Columns": "کالم", "Cards": "کارڈز", "People": "افراد", "Price tiers": "قیمت کے درجے",
  "Add": "شامل کریں", "Short text": "مختصر متن", "Role": "کردار", "Name": "نام", "Tier name": "درجے کا نام", "Features, one per line": "خصوصیات، ہر سطر پر ایک", "Icon keyword, e.g. shield": "آئیکن کا لفظ، مثلاً shield",
  "Date or year": "تاریخ یا سال",
  // layouts
  "Cover": "سرورق", "Agenda": "ایجنڈا", "Section divider": "حصے کا آغاز", "Bullet points": "نکات", "Bullets and picture": "نکات اور تصویر", "Full-page picture": "پورے صفحے کی تصویر",
  "Two columns": "دو کالم", "Comparison": "موازنہ", "Icon cards": "آئیکن کارڈز", "Big numbers": "بڑے اعداد", "Timeline": "ٹائم لائن", "Big statement": "بڑا پیغام", "Team": "ٹیم", "Chart": "چارٹ", "Closing": "اختتام",
  // AI chips
  "Make it shorter": "مختصر کریں", "Simpler words": "آسان الفاظ", "More detail": "مزید تفصیل", "Turn into icon cards": "آئیکن کارڈز بنائیں", "Turn into steps": "مراحل بنائیں",
  "More persuasive": "زیادہ قائل کرنے والا", "Translate to Urdu": "اردو میں ترجمہ", "Translate to English": "انگریزی میں ترجمہ",
  // share
  "Share this deck": "یہ پریزنٹیشن شیئر کریں", "Anyone with the link can view the slides in a browser. No account needed.": "لنک رکھنے والا کوئی بھی براؤزر میں سلائیڈز دیکھ سکتا ہے۔ اکاؤنٹ کی ضرورت نہیں۔",
  "Link sharing": "لنک سے شیئرنگ", "Off": "بند", "Share link": "شیئر لنک", "Allow downloading the PowerPoint": "پاور پوائنٹ ڈاؤن لوڈ کی اجازت دیں",
  "Viewers can save their own copy": "دیکھنے والے اپنی نقل محفوظ کر سکتے ہیں", "Done": "ہو گیا", "Link copied.": "لنک کاپی ہو گیا۔",
  "On: anyone with the link can view": "آن: لنک رکھنے والا کوئی بھی دیکھ سکتا ہے", "Off: only you can see this deck": "بند: یہ پریزنٹیشن صرف آپ دیکھ سکتے ہیں",
  // decks
  "New deck": "نئی پریزنٹیشن", "No decks yet": "ابھی کوئی پریزنٹیشن نہیں", "Make your first deck": "اپنی پہلی پریزنٹیشن بنائیں",
  "Describe a topic or upload a file, and your first deck is ready in about a minute.": "موضوع لکھیں یا فائل اپ لوڈ کریں، آپ کی پہلی پریزنٹیشن تقریباً ایک منٹ میں تیار ہوگی۔",
  "Delete deck": "پریزنٹیشن حذف کریں", "Deck deleted.": "پریزنٹیشن حذف ہو گئی۔", "This deck is still being made.": "یہ پریزنٹیشن ابھی بن رہی ہے۔",
  // pricing and account
  "One plan for every Radixyn tool": "ہر Radixyn ٹول کے لیے ایک پلان", "Your plan also unlocks the other Radixyn tools on the same account. Cancel any time.": "آپ کا پلان اسی اکاؤنٹ پر Radixyn کے باقی ٹولز بھی کھول دیتا ہے۔ جب چاہیں ختم کریں۔",
  "Prices in US dollars. Paying by bank transfer, JazzCash or Easypaisa? Write to us and we'll turn your plan on by hand.": "قیمتیں امریکی ڈالر میں۔ بینک ٹرانسفر، جاز کیش یا ایزی پیسہ سے ادائیگی؟ ہمیں لکھیں، ہم آپ کا پلان خود چالو کر دیں گے۔",
  "Most popular": "سب سے مقبول", "/ month": "/ ماہانہ", "Your plan": "آپ کا پلان", "Start free": "مفت شروع کریں",
  "Try it and make a few decks every month.": "آزمائیں اور ہر مہینے چند پریزنٹیشنز بنائیں۔", "For students, teachers and freelancers who present often.": "طلبہ، اساتذہ اور فری لانسرز کے لیے جو اکثر پریزنٹ کرتے ہیں۔",
  "For agencies and teams making decks every day.": "ایجنسیوں اور ٹیموں کے لیے جو روز پریزنٹیشنز بناتی ہیں۔",
  "PowerPoint and PDF downloads": "پاور پوائنٹ اور PDF ڈاؤن لوڈ", "No Radixyn line on slides": "سلائیڈز پر Radixyn کی سطر نہیں", "Small “Made with Radixyn” line on slides": "سلائیڈز پر چھوٹی سی “Made with Radixyn” سطر",
  "Your brand colours": "آپ کے برانڈ کے رنگ", "API access": "API تک رسائی", "Works in every Radixyn tool": "ہر Radixyn ٹول میں کام کرتا ہے",
  "Change plan": "پلان بدلیں", "This month": "اس مہینے", "Decks": "پریزنٹیشنز", "Brand colours": "برانڈ کے رنگ", "New decks use your colours on top of any theme.": "نئی پریزنٹیشنز کسی بھی تھیم پر آپ کے رنگ استعمال کریں گی۔",
  "Main colour": "بنیادی رنگ", "Accent colour": "نمایاں رنگ", "Save brand colours": "برانڈ کے رنگ محفوظ کریں", "API keys": "API کیز", "API reference": "API حوالہ",
  "Key name, e.g. my website": "کی کا نام، مثلاً میری ویب سائٹ", "Create key": "کی بنائیں", "No keys yet.": "ابھی کوئی کی نہیں۔", "Key copied.": "کی کاپی ہو گئی۔",
  "Copy it now. For safety it isn't shown again.": "ابھی کاپی کر لیں۔ حفاظت کے لیے یہ دوبارہ نہیں دکھائی جائے گی۔",
  "You're trying Radixyn Slides without an account.": "آپ بغیر اکاؤنٹ کے Radixyn Slides آزما رہے ہیں۔", "Brand colours saved. New decks will use them.": "برانڈ کے رنگ محفوظ ہو گئے۔ نئی پریزنٹیشنز میں استعمال ہوں گے۔",
  // auth
  "Welcome back": "خوش آمدید", "Create your account": "اپنا اکاؤنٹ بنائیں", "Create account": "اکاؤنٹ بنائیں", "Log in or sign up": "لاگ اِن یا سائن اپ",
  "One Radixyn account works in every Radixyn tool.": "ایک Radixyn اکاؤنٹ ہر Radixyn ٹول میں کام کرتا ہے۔", "Email": "ای میل", "Password": "پاس ورڈ", "At least 8 characters.": "کم از کم 8 حروف۔", "Cancel": "منسوخ",
  "You're logged in.": "آپ لاگ اِن ہو گئے۔", "Account created. Your decks are saved to it.": "اکاؤنٹ بن گیا۔ آپ کی پریزنٹیشنز اس میں محفوظ ہیں۔",
  "Create your account first, so the plan is saved to it.": "پہلے اکاؤنٹ بنائیں تاکہ پلان اس میں محفوظ ہو۔",
  // toasts
  "Rewriting this slide…": "یہ سلائیڈ دوبارہ لکھی جا رہی ہے…", "Slide rewritten. Undo brings back the old one.": "سلائیڈ دوبارہ لکھی گئی۔ واپس کریں سے پرانی آ جائے گی۔",
  "Writing a new slide…": "نئی سلائیڈ لکھی جا رہی ہے…", "Finding a free-to-use photo…": "مفت تصویر تلاش ہو رہی ہے…", "Adding your picture…": "آپ کی تصویر لگ رہی ہے…", "Removing the picture…": "تصویر ہٹائی جا رہی ہے…",
  "Slide deleted. Press Undo to bring it back.": "سلائیڈ حذف ہو گئی۔ واپس لانے کے لیے واپس کریں دبائیں۔",
  "Thank you! Your plan turns on in a few seconds.": "شکریہ! آپ کا پلان چند سیکنڈ میں چالو ہو جائے گا۔", "Payments aren't set up on this server yet.": "اس سرور پر ابھی ادائیگی کا انتظام نہیں۔",
  "Use the same email as your Radixyn account on Gumroad.": "گم روڈ پر وہی ای میل استعمال کریں جو آپ کے Radixyn اکاؤنٹ کی ہے۔",
  // templated
  "{n} of {m} decks left this month": "اس مہینے {m} میں سے {n} پریزنٹیشنز باقی", "Up to {n} on your plan": "آپ کے پلان پر زیادہ سے زیادہ {n}",
  "Slide {n} of {m}": "سلائیڈ {n} از {m}", "{n} slides": "{n} سلائیڈز", "{n} decks a month": "ہر مہینے {n} پریزنٹیشنز", "Up to {n} slides per deck": "ہر پریزنٹیشن میں زیادہ سے زیادہ {n} سلائیڈز",
  "Upload files up to {n} MB ({m} pages)": "{n} MB ({m} صفحات) تک کی فائلیں", "Upgrade to {n}": "{n} پر اپ گریڈ کریں", "Opened {n} times": "{n} بار کھولا گیا",
  "{n} things to look at": "{n} چیزیں دیکھنے کی ہیں", "Reading {n}…": "{n} پڑھی جا رہی ہے…", "Your plan allows up to {n} slides. Upgrade for more.": "آپ کا پلان زیادہ سے زیادہ {n} سلائیڈز کی اجازت دیتا ہے۔ زیادہ کے لیے اپ گریڈ کریں۔",
  "Making a copy in {n}": "{n} میں نقل بن رہی ہے", "Copy the deck": "پریزنٹیشن کی نقل",
  // theme names and footer
  "Midnight": "آدھی رات", "Sabz (green)": "سبز", "Sunrise": "طلوعِ آفتاب", "Ocean": "سمندر", "Forest": "جنگل", "Mono": "سادہ", "Royal": "شاہی", "Classroom": "کلاس روم",
  "Radixyn Slides · Photos via Openverse (CC0, public domain, CC BY), credited in every deck · Icons by Lucide ·": "Radixyn Slides · تصاویر Openverse سے (CC0، پبلک ڈومین، CC BY)، ہر پریزنٹیشن میں کریڈٹ کے ساتھ · آئیکن Lucide کے ·",
  "Roman Urdu": "رومن اردو",
  // shared viewer page
  "Download PowerPoint": "پاور پوائنٹ ڈاؤن لوڈ کریں", "Loading…": "لوڈ ہو رہا ہے…", "Made with Radixyn Slides": "Radixyn Slides سے بنی", "Make your own presentation": "اپنی پریزنٹیشن بنائیں",
  "Make your own": "اپنی بنائیں", "Shared presentation": "شیئر کی گئی پریزنٹیشن", "This link isn't available": "یہ لنک دستیاب نہیں", "Try it free": "مفت آزمائیں",
  "Turn a topic or a PDF into an editable PowerPoint in English, Urdu or Roman Urdu.": "کسی موضوع یا PDF کو انگریزی، اردو یا رومن اردو میں قابلِ ترمیم پاور پوائنٹ میں بدلیں۔",
  "All slides": "تمام سلائیڈز", "It may have been turned off by its owner.": "ہو سکتا ہے اس کے مالک نے اسے بند کر دیا ہو۔", "Next slide": "اگلی سلائیڈ", "Previous slide": "پچھلی سلائیڈ",
  "No notes on this slide.": "اس سلائیڈ پر کوئی نوٹس نہیں۔", "Previous": "پچھلی", "Next": "اگلی", "Close": "بند کریں",
  // starter templates
  "Start from a slide plan": "سلائیڈ پلان سے شروع کریں", "A proven slide order for common decks. The AI writes it for your topic.": "عام پریزنٹیشنز کے لیے آزمودہ ترتیب۔ AI اسے آپ کے موضوع کے لیے لکھتا ہے۔",
  "Template": "سانچہ", "Clear": "ہٹائیں", "Slide order": "سلائیڈز کی ترتیب",
  "Paste straight from Excel or Google Sheets, or type label | number per line. A first row of names makes several series.": "ایکسل یا گوگل شیٹس سے سیدھا پیسٹ کریں، یا ہر سطر پر نام | عدد لکھیں۔ پہلی قطار میں نام ہوں تو کئی سیریز بنتی ہیں۔",
  "Paste straight from Excel or Google Sheets, or type one row per line with cells split by |. The first row is the header.": "ایکسل یا گوگل شیٹس سے سیدھا پیسٹ کریں، یا ہر سطر ایک قطار لکھیں اور خانے | سے الگ کریں۔ پہلی قطار سرخی ہے۔",
  "Column": "کالم", "Bar": "بار", "Line": "لائن", "Pie": "پائی", "Doughnut": "ڈونٹ",
  // brand logo
  "Brand kit": "برانڈ کٹ", "New decks use your colours and logo on top of any theme.": "نئی پریزنٹیشنز کسی بھی تھیم پر آپ کے رنگ اور لوگو استعمال کریں گی۔",
  "No logo yet": "ابھی کوئی لوگو نہیں", "Logo": "لوگو", "Upload logo": "لوگو اپ لوڈ کریں",
  "On the cover and in the corner of every slide. A PNG with a see-through background looks best, up to 2 MB.": "سرورق پر اور ہر سلائیڈ کے کونے میں۔ شفاف پس منظر والی PNG سب سے اچھی لگتی ہے، 2 MB تک۔",
  "Adding your logo…": "آپ کا لوگو لگ رہا ہے…", "Logo saved. New decks will show it.": "لوگو محفوظ ہو گیا۔ نئی پریزنٹیشنز میں نظر آئے گا۔", "Logo removed.": "لوگو ہٹا دیا گیا۔",
  "Your logo and brand colours": "آپ کا لوگو اور برانڈ کے رنگ", "Your logo": "آپ کا لوگو",
  // presenting
  "Presenter view": "پیش کار کا منظر", "Presenter view: your notes, a timer and the next slide": "پیش کار کا منظر: آپ کے نوٹس، ٹائمر اور اگلی سلائیڈ",
  "Pause timer": "ٹائمر روکیں", "Resume timer": "ٹائمر چلائیں", "Restart timer": "ٹائمر دوبارہ شروع کریں",
  "Open audience window": "سامعین کی ونڈو کھولیں", "Audience window open": "سامعین کی ونڈو کھلی ہے", "Black screen": "سیاہ اسکرین", "Show slide": "سلائیڈ دکھائیں",
  "Slides only": "صرف سلائیڈز", "The audience sees a black screen": "سامعین کو سیاہ اسکرین نظر آ رہی ہے", "This is the last slide": "یہ آخری سلائیڈ ہے",
  "Smaller text": "چھوٹا متن", "Bigger text": "بڑا متن",
  "Your browser blocked the new window. Allow pop-ups for this site and try again.": "آپ کے براؤزر نے نئی ونڈو روک دی۔ اس سائٹ کے لیے پاپ اپ کی اجازت دیں اور دوبارہ کوشش کریں۔",
  "Audience": "سامعین", "Waiting for the presenter": "پیش کار کا انتظار ہے", "Keep the presenter view open in the other window.": "دوسری ونڈو میں پیش کار کا منظر کھلا رکھیں۔",
  "Press F for full screen. Drag this window to the projector first.": "پوری اسکرین کے لیے F دبائیں۔ پہلے یہ ونڈو پروجیکٹر والی اسکرین پر لے جائیں۔",
  "The presentation has ended": "پریزنٹیشن ختم ہو گئی", "You can close this window.": "آپ یہ ونڈو بند کر سکتے ہیں۔",
  "This browser can't link the two windows. Use Present in the editor instead.": "یہ براؤزر دونوں ونڈوز کو نہیں جوڑ سکتا۔ ایڈیٹر میں پیش کریں استعمال کریں۔",
  // version history
  "History": "تاریخچہ", "Version history": "پرانے نسخے",
  "A copy is kept when the deck is made, every 10 minutes while you edit, and before the AI or a picture change touches it. The last 30 are kept.": "پریزنٹیشن بنتے وقت، ترمیم کے دوران ہر 10 منٹ بعد، اور AI یا تصویر کی تبدیلی سے پہلے ایک نقل محفوظ ہوتی ہے۔ آخری 30 نقلیں رکھی جاتی ہیں۔",
  "First draft": "پہلا مسودہ", "Saved while you edited": "ترمیم کے دوران محفوظ", "Before the AI rewrote a slide": "AI کے سلائیڈ دوبارہ لکھنے سے پہلے",
  "Before the AI added a slide": "AI کے سلائیڈ شامل کرنے سے پہلے", "Before a picture change": "تصویر بدلنے سے پہلے",
  "Before you brought back an earlier version": "پرانا نسخہ واپس لانے سے پہلے", "Saved copy": "محفوظ نقل", "Bring back": "واپس لائیں",
  "No earlier versions yet.": "ابھی کوئی پرانا نسخہ نہیں۔", "Today, {n}": "آج، {n}", "Bringing back that version…": "وہ نسخہ واپس لایا جا رہا ہے…",
  "Earlier version is back. The version you had is saved in History.": "پرانا نسخہ واپس آ گیا۔ آپ کا پچھلا نسخہ تاریخچے میں محفوظ ہے۔",
  // deck check messages
  "Too much text for this slide; split it or cut words.": "اس سلائیڈ پر بہت زیادہ متن ہے؛ اسے دو حصوں میں بانٹیں یا الفاظ کم کریں۔",
  "Text is small; it may be hard to read.": "متن چھوٹا ہے؛ پڑھنا مشکل ہو سکتا ہے۔", "Lots of empty space on this slide.": "اس سلائیڈ پر بہت خالی جگہ ہے۔",
  "Another slide has the same title.": "ایک اور سلائیڈ کا بھی یہی عنوان ہے۔", "No speaker notes.": "بولنے کے نوٹس نہیں۔",
  "The title is long; aim for one line.": "عنوان لمبا ہے؛ ایک سطر میں رکھیں۔",
  "These figures are examples, since the deck was made from a topic. Replace them with your own before presenting.": "یہ اعداد مثال کے طور پر ہیں کیونکہ پریزنٹیشن موضوع سے بنی ہے۔ پیش کرنے سے پہلے اپنے اصل اعداد لگائیں۔",
};
const LANG = { cur: localStorage.getItem("rs-ui") === "ur" ? "ur" : "en" };
function tr(en, vars) {
  let s = LANG.cur === "ur" && UR[en] ? UR[en] : en;
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(v);
  return s;
}
const SKIP = "[data-no-i18n],textarea,input,select option[data-raw],.thumb,.canvas,.fb,.deck-card h3,.ed-title,.ol-body,.issue span,.mono,.credit";
function trAttrs(el) { for (const a of ["placeholder", "aria-label", "title"]) { const v = el.getAttribute(a); if (v && UR[v]) el.setAttribute(a, UR[v]); } }
function trNode(node) {
  if (LANG.cur !== "ur") return;
  if (node.nodeType === 3) {
    const p = node.parentElement; if (!p || p.closest(SKIP)) return;
    const raw = node.nodeValue, key = raw.trim();
    if (key && UR[key]) node.nodeValue = raw.replace(key, UR[key]);
    return;
  }
  if (node.nodeType !== 1 || node.closest("[data-no-i18n],script,style")) return;
  trAttrs(node);
  const w = document.createTreeWalker(node, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  let n; while ((n = w.nextNode())) { if (n.nodeType === 3) trNode(n); else if (!n.closest("[data-no-i18n]")) trAttrs(n); }
}
function applyLang() {
  const ur = LANG.cur === "ur";
  document.documentElement.lang = ur ? "ur" : "en"; document.documentElement.dir = ur ? "rtl" : "ltr";
  if (ur) {
    trNode(document.body);
    const h = document.getElementById("h-create"); if (h) h.innerHTML = "ایسی پریزنٹیشنز جو پاور پوائنٹ میں <em>بالکل ٹھیک</em> کھلیں";
    new MutationObserver((muts) => { for (const m of muts) { if (m.type === "characterData") trNode(m.target); else m.addedNodes.forEach(trNode); } })
      .observe(document.body, { childList: true, subtree: true, characterData: true });
  }
}
function setLang(l) { localStorage.setItem("rs-ui", l); location.reload(); }
applyLang();
