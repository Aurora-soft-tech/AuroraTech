// Strings used by scripts (3D labels, woven words, form messages, project gallery).
export const LANG = (document.documentElement.lang || 'en').startsWith('ar') ? 'ar' : 'en';
export const RTL = LANG === 'ar';

const STRINGS = {
  en: {
    // what the shuttle weaves into the aurora: "everything you build"
    words: ['WEBSITES', 'MOBILE APPS', 'AI AGENTS', 'CHATBOTS', 'ONLINE STORES', 'DASHBOARDS', 'BRANDS'],
    weaveFont: '600 {px}px "Instrument Sans", "Helvetica Neue", Arial, sans-serif',
    loading: 'Loading',
    services: ['AI & ML', 'Web', 'Mobile apps', 'Design', 'Marketing', 'Data', 'Cloud & care'],
    disciplines: ['Chatbots', 'Voice assistants', 'AI copilots', 'Company knowledge (RAG)', 'AI agents', 'Image recognition', 'Document AI',
      'Arabic & English NLP', 'Forecasting', 'Recommendations', 'Generative media', 'Custom models', 'Safe & reliable AI', 'AI strategy'],
    snap: { raw: 'Your data, as it arrives', reed: 'Snapplyze reads it', insight: 'What changed · why · what next' },
    loom: ['Back beam', 'Pattern frames', 'Shuttle & reed', 'Cloth beam'],
    reading: 'Card on top reads',
    originParts: ['The program: a punched card', 'Each hole lifts a thread', 'Row by row, a picture'],
    more: ['Read more', 'Show less'],
    swipeHint: 'Swipe sideways to look around',
    sections: 'Sections',
    originDesigns: { flower: 'a flower', logo: 'our logo', app: 'a mobile app', chat: 'an AI chat' },
    sound: {
      on: 'Sound is on. Run your cursor across the light', touch: 'Sound is on. Tap the light to play it',
      armed: 'Click anywhere for sound, then run your cursor across the light', armedTouch: 'Tap anywhere for sound, then tap the light',
      off: 'Turn on sound, then run your cursor across the light', offTouch: 'Turn on sound, then tap the light to play it',
    },
    form: {
      missing: 'Almost there. We still need: ',
      name: 'your name', email: 'a valid email', message: 'a short message (10+ characters)',
      sending: 'Sending…', sent: 'Thank you! We received your message and will reply within one business day.',
      mailto: 'Your email app should open with your message ready to send.',
    },
  },
  ar: {
    words: ['مواقع', 'تطبيقات', 'وكلاء أذكياء', 'شات بوت', 'متاجر', 'لوحات بيانات', 'هويات بصرية'],
    weaveFont: '700 {px}px "IBM Plex Sans Arabic", "Segoe UI", Tahoma, sans-serif',
    loading: 'جارٍ التحميل',
    services: ['الذكاء الاصطناعي', 'المواقع', 'تطبيقات الموبايل', 'التصميم', 'التسويق', 'البيانات', 'السحابة والصيانة'],
    disciplines: ['شات بوت', 'المساعد الصوتي', 'مساعدون أذكياء', 'معلومات الشركة (RAG)', 'وكلاء ذكاء اصطناعي', 'التعرّف على الصور', 'قراءة المستندات',
      'العربية والإنجليزية', 'توقّع المبيعات', 'التوصيات', 'محتوى بالذكاء الاصطناعي', 'نماذج مخصّصة', 'أمان وموثوقية', 'الاستراتيجية'],
    snap: { raw: 'بياناتك كما تصل', reed: 'يقرؤها Snapplyze', insight: 'ما الذي تغيّر · لماذا · ماذا بعد' },
    loom: ['الأسطوانة الخلفية', 'إطارات النقشة', 'المكّوك والمشط', 'أسطوانة القماش'],
    reading: 'البطاقة في الأعلى تقول',
    originParts: ['البرنامج: بطاقة مثقوبة', 'كل ثقب يرفع خيطًا', 'صفًا بعد صف تظهر الصورة'],
    more: ['اقرأ المزيد', 'عرض أقل'],
    swipeHint: 'اسحب يمينًا أو يسارًا لتتجوّل حول المشهد',
    sections: 'الأقسام',
    originDesigns: { flower: 'زهرة', logo: 'شعارنا', app: 'تطبيق موبايل', chat: 'محادثة ذكاء اصطناعي' },
    sound: {
      on: 'الصوت يعمل. حرّك المؤشر فوق الضوء', touch: 'الصوت يعمل. المس الضوء لتعزف عليه',
      armed: 'اضغط في أي مكان لتشغيل الصوت، ثم حرّك المؤشر فوق الضوء', armedTouch: 'المس الشاشة لتشغيل الصوت، ثم المس الضوء',
      off: 'شغّل الصوت، ثم حرّك المؤشر فوق الضوء', offTouch: 'شغّل الصوت، ثم المس الضوء لتعزف عليه',
    },
    form: {
      missing: 'خطوة أخيرة! ينقصنا: ',
      name: 'اسمك', email: 'بريد إلكتروني صحيح', message: 'رسالة قصيرة (10 أحرف على الأقل)',
      sending: 'جارٍ الإرسال…', sent: 'شكرًا لك! وصلتنا رسالتك، وسنردّ عليك خلال يوم عمل واحد.',
      mailto: 'سيفتح تطبيق البريد لديك والرسالة جاهزة للإرسال.',
    },
  },
};

export const T = STRINGS[LANG];

/** Prefix a site path with the language folder. */
export const path = (p) => (LANG === 'ar' ? `/ar${p}` : p);

/**
 * The projects, in the order of the cards on the home page (data-open="0", "1", …).
 * `key` is the folder in assets/work: cover.webp (woven on the frame, 1920×1016), cover-m.webp
 * (the same, lighter, for phones) and 1.webp … <shots>.webp (gallery, 1600×900).
 * Leave `url` out when there is no live site to visit: the gallery then shows no link.
 */
export const PROJECTS = [
  {
    key: 'snapplyze', title: 'Snapplyze', url: 'https://www.snapplyze.ai/', shots: 4, ratio: '16 / 10',
    en: { tag: 'Our own product · AI data analyst', desc: 'Most analytics tools show you numbers. Snapplyze tells you what they mean, and what to do next. Ask in plain words, and every answer explains its reasoning, shows its evidence and ends with a clear next step.' },
    ar: { tag: 'منتجنا الخاص · تحليل بيانات بالذكاء الاصطناعي', desc: 'أغلب أدوات التحليل تعرض لك أرقامًا فقط. أما Snapplyze فيشرح لك ماذا تعني هذه الأرقام، وماذا تفعل بعدها. اسأل بأسلوبك العادي، وكل إجابة تشرح كيف وصلت إلى النتيجة، وتعرض الدليل، وتنتهي بخطوة واضحة.' },
  },
  {
    key: 'shutterstory', title: 'ShutterStory', url: 'https://shutterstory.net/', shots: 6,
    en: { tag: 'Photography · Online shop · UAE', desc: 'A photography platform built as a navigable 3D museum. Visitors walk through themed exhibition rooms, each telling a story through its photographs, then buy a canvas print, restore an old photo or book a shoot.' },
    ar: { tag: 'تصوير · متجر إلكتروني · الإمارات', desc: 'منصة تصوير فوتوغرافي مبنية كمتحف ثلاثي الأبعاد. يتجوّل الزوار في قاعات عرض بموضوعات مختلفة، تحكي كل منها قصة من خلال صورها، ثم يشترون مطبوعة على كانفاس أو يرمّمون صورة قديمة أو يحجزون جلسة تصوير.' },
  },
  {
    // no url: the shop pages of uplo-store.com only show placeholder products (checked 2026-12-18)
    key: 'uplo', title: 'UPLO', shots: 4,
    en: { tag: 'Fashion · Online store', desc: 'A minimal online store where the brand comes first. Shoppers are guided step by step: choose a colour (black, white or grey), pick a category, add to the cart and check out, in Arabic or English.' },
    ar: { tag: 'أزياء · متجر إلكتروني', desc: 'متجر إلكتروني بسيط تأتي فيه العلامة التجارية أولًا. رحلة تسوّق موجّهة خطوة بخطوة: اختر لونك (أسود أو أبيض أو رمادي)، ثم الفئة، وأضف إلى السلة وأتمّ الطلب، بالعربية أو الإنجليزية.' },
  },
  {
    key: 'latin', title: 'Latin', url: 'https://latin-ten.vercel.app/', shots: 3,
    en: { tag: 'Beauty · Online store', desc: 'Latin is a beauty brand known for its lip gloss. To match its chic, playful identity, we designed and built an online store that carries the brand\'s look into every step of shopping.' },
    ar: { tag: 'تجميل · متجر إلكتروني', desc: 'Latin علامة تجميل تشتهر بملمّع الشفاه. ولتناسب هويتها الأنيقة والمرحة، صمّمنا وطوّرنا لها متجرًا إلكترونيًا ينقل روح العلامة إلى كل خطوة من خطوات التسوّق.' },
  },
  {
    key: 'physiorehab', title: 'PhysioRehab', shots: 2,
    en: { tag: 'Healthcare · Website & mobile app', desc: 'A website and mobile app for a physical therapy clinic, designed to make every step between patient and doctor simple: booking by branch, doctor and time, treatment history, the doctor\'s instructions and direct chat.' },
    ar: { tag: 'رعاية صحية · موقع وتطبيق موبايل', desc: 'موقع وتطبيق موبايل لعيادة علاج طبيعي، صُمّما لتبسيط كل خطوة بين المريض والطبيب: حجز المواعيد حسب الفرع والطبيب والوقت، وسجلّ الجلسات، وتعليمات الطبيب، ومحادثة مباشرة معه.' },
  },
  {
    key: 'quellor', title: 'Quellor', url: 'https://quellor.net', shots: 4,
    en: { tag: 'Social platform · Publishing', desc: 'A blogging social platform built for creators. Quellor gives people a home for longer thoughts, stories and news, as an alternative to endless short videos.' },
    ar: { tag: 'منصة اجتماعية · نشر', desc: 'منصة تدوين اجتماعية لصنّاع المحتوى. تمنح Quellor الناس مساحة للكتابة الطويلة والقصص والأخبار، كبديل للفيديوهات القصيرة التي لا تنتهي.' },
  },
];
