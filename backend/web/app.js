/* Sahti MVP web client (SRS §13 screens). Plain JavaScript, no build step.
   The v1 target is the Flutter Android app (ADR 0004); this client exercises the same API. */
"use strict";

const T = {
  fr: {
    draft: "DONNÉES DE DÉMONSTRATION (BROUILLON) — NE PAS UTILISER POUR DE VRAIS SOINS",
    signupTitle: "Créer un compte", email: "Email", password: "Mot de passe (8 caractères minimum)",
    adult: "J'ai 18 ans ou plus.",
    consentText: "Sahti enregistre vos informations de santé (profil, réponses) de façon chiffrée, uniquement pour vous conseiller. Vous pouvez tout supprimer à tout moment.",
    consent: "J'accepte que mes données de santé soient enregistrées.",
    disclaimerText: "Sahti est votre premier pas vers le mieux-être, pas un remplacement de votre médecin. Quand Sahti dit « consultez un médecin », faites-le.",
    disclaimer: "J'ai compris.",
    create: "Créer mon compte", haveAccount: "J'ai déjà un compte", login: "Se connecter", loginTitle: "Connexion",
    noAccount: "Créer un compte", logout: "Déconnexion", home: "Accueil", addSelf: "Créer mon profil", addChild: "Ajouter un enfant",
    feelSick: "Je me sens malade", history: "Historique", edit: "Modifier", ageLabel: "Âge :", emailHelp: "Une adresse comme nom@exemple.com.", passwordHelp: "Au moins 8 caractères.", nameHelp: "De 2 à 80 lettres, sans chiffres.", dobSelfHelp: "Votre propre profil est réservé aux 18 ans et plus.", dobChildHelp: "Un profil d'enfant est réservé aux moins de 18 ans.",
    weightAdultHelp: "Entre 30 et 300 kg.", weightChildHelp: "Entre 8 et 150 kg.", heightAdultHelp: "Entre 120 et 230 cm.", heightChildHelp: "Entre 50 et 200 cm.", numberHelp: "Écrivez un nombre, par exemple 3.", chooseHelp: "Choisissez une réponse.",
    answerFor: "Répondez pour", passwordShort: "Mot de passe", showPw: "Afficher", hidePw: "Masquer", needDisc: "Cochez « J'ai compris » pour continuer.",
    consentTitle: "Accord pour vos données de santé", consentOn: "Vous l'avez donné. Pour le retirer, supprimez votre compte : tout sera effacé.",
    deleteProfile: "Supprimer ce profil", deleteProfileHelp: "Le profil de {name} et toutes ses consultations seront effacés. C'est définitif.", deleteForGood: "Supprimer définitivement", and: "et",
    under2: "Moins de 2 ans : Sahti vous orientera vers un médecin.",
    expired: "Une consultation commencée le {d} n'a pas été terminée en 24 heures. Elle a été fermée. Vous pouvez en commencer une nouvelle.",
    profileTitle: "Profil de santé", childProfileTitle: "Profil de l'enfant",
    fullName: "Nom complet", dob: "Date de naissance", sex: "Sexe", female: "Femme / fille", male: "Homme / garçon",
    weight: "Poids (kg)", height: "Taille (cm, facultatif)",
    sureWeight: "Êtes-vous sûr(e) de ce poids ?", sureWeightHelp: "Si vous n'êtes pas sûr(e), Sahti utilisera la dose prévue pour un poids plus faible.",
    yes: "Oui", no: "Non", notSure: "Je ne sais pas", unsure: "Je ne sais pas",
    smoking: "Tabac", NEVER: "Jamais", FORMER: "Ancien fumeur", CURRENT: "Fume actuellement",
    alcohol: "Alcool", NONE: "Jamais", OCCASIONAL: "Parfois", REGULAR: "Régulièrement",
    pregnancy: "Enceinte ?", breastfeeding: "Allaitement ?",
    allergies: "Allergies", conditions: "Maladies connues", medications: "Médicaments pris actuellement",
    none: "Aucun(e)", 
    find: { allergies: "Chercher une allergie (ex. : œuf, pénicilline)", conditions: "Chercher une maladie (ex. : diabète, asthme)", medications: "Chercher un médicament ou une marque (ex. : Doliprane)" },
    otherHint: "Écrivez un nom, puis touchez la bonne proposition.", add: "Ajouter", meant: "Vouliez-vous dire :", chooseOne: "Choisissez une proposition ou gardez votre texte.", keepText: "Garder",
    notKnown: "n'est pas reconnu : aucun médicament ne sera proposé.", notChecked: "est reconnu, mais un pharmacien doit encore le vérifier : aucun médicament ne sera proposé.",
    save: "Enregistrer", cancel: "Annuler", back: "Retour",
    beforeTitle: "Avant de commencer", pregnantNow: "Êtes-vous enceinte en ce moment ?",
    childWeightNow: "Quel est le poids de l'enfant aujourd'hui (kg) ?", newMeds: "Prenez-vous un nouveau médicament depuis la dernière fois ?",
    updateProfile: "Mettre à jour le profil", continue: "Continuer",
    describeTitle: "Décrivez ce que vous ressentez", describeHelp: "Exemple : « J'ai mal à la gorge et de la fièvre depuis hier ».",
    describeHint: "N'écrivez pas de noms, d'adresses ni de numéros de téléphone.",
    send: "Envoyer", skip: "Passer — posez-moi des questions",
    importantQ: "Question importante", question: "Question", undo: "Revenir à la question précédente",
    confirmTitle: "Avons-nous bien compris ?", confirmHelp: "Décochez ce qui est faux. Seules les réponses cochées seront utilisées.",
    confirm: "Confirmer", fallback: "Passons par quelques questions.", probable: "Cause probable", confidence: "Confiance", why: "Pourquoi", mentioned: "Vous avez aussi écrit :", mentionedDo: "Sahti en a tenu compte pour ce résultat. Si c'est exact, ajoutez-le au profil.", unexplained: "Ce résultat n'explique pas :", unexplainedDo: "Si cela vous gêne, faites une autre consultation ou demandez à un médecin.",
    remedies: "Remèdes naturels (à essayer d'abord)", medicines: "Médicaments sans ordonnance",
    excluded: "Non proposés pour ce profil", followUp: "Suivi",
    noMed: "Sahti n'a pas de médicament à proposer ici. Demandez conseil à un pharmacien.",
    noSafeMed: "Aucun médicament sûr ne peut être proposé pour ce profil. Demandez conseil à un pharmacien.",
    unchecked: "Éléments non vérifiés du profil :", weightUsed: "Poids incertain : la dose est celle d'un poids plus faible (par sécurité).",
    stillLikely: "Causes encore possibles", understood: "J'ai compris", newConsult: "Retour à l'accueil",
    dangerTitle: "Attention", dangerContinue: "Je continue",
    historyTitle: "Historique", noHistory: "Aucune consultation pour l'instant.", open: "Ouvrir",
    statusIN_PROGRESS: "En cours", statusABANDONED: "Expirée", statusCOMPLETED: "Terminée", statusAWAITING_ACK: "À lire",
    rtILLNESS: "Résultat", rtUNCERTAIN: "Incertain", rtREFERRAL_AGE: "Médecin (âge)", rtREFERRAL_OUT_OF_SCOPE: "Médecin",
    rtREFERRAL_FAILURE: "Erreur — médecin", rtREFERRAL_DANGER: "Urgence : appelez les secours", resume: "Reprendre",
    settings: "Réglages", deleteAccount: "Supprimer mon compte", deleteHelp: "Toutes vos données seront effacées. Entrez votre mot de passe pour confirmer.",
    skipLink: "Aller au contenu", brandLabel: "Sahti — accueil", menu: "Menu", warning: "Avertissement", kg: "kg",
    language: "Langue", consentMissing: "Votre accord est nécessaire pour enregistrer des données de santé.", giveConsent: "Donner mon accord",
    dataVersion: "Données :", genericError: "Erreur technique. Réessayez.",
    netError: "Connexion perdue. Vos réponses sont enregistrées.", urgentHelp: "Si c'est urgent, n'attendez pas, appelez :",
    offlineTitle: "Pas de connexion", retrying: "Connexion difficile… nouvel essai.", offline: "Sahti n'arrive pas à joindre le serveur. Vous êtes toujours connecté(e) à votre compte.", retry: "Réessayer",
    listNeeded: "Pour chaque liste, choisissez au moins un élément ou cochez « Aucun(e) » :",
    completeProfile: "Avant de continuer, complétez ce profil :", resumeHint: "Une consultation n'est pas terminée.",
    showMore: "Afficher plus",
    emailUse: "Vérifiez-le bien : c'est là que vous recevrez un code si vous oubliez votre mot de passe.",
    forgotPw: "Mot de passe oublié ?", resetTitle: "Nouveau mot de passe",
    resetLead: "Écrivez l'email de votre compte : vous y recevrez un code.", sendCode: "Recevoir le code",
    codeSent: "Si un compte existe avec cet email, un code valable {n} minutes vient d'y être envoyé. Regardez aussi dans les indésirables.",
    codeOutbox: "Version de démonstration : aucun email n'est envoyé. Le message est dans le dossier « outbox », à côté de la base de données, sur l'ordinateur où tourne Sahti.",
    code: "Code reçu", codeHelp: "8 chiffres, par exemple 1234 5678.", newPw: "Nouveau mot de passe (8 caractères minimum)", changePw: "Changer le mot de passe",
    resendCode: "Recevoir un autre code", backToLogin: "Retour à la connexion",
    pwChangedTitle: "Mot de passe changé", pwChanged: "Tous les appareils ont été déconnectés. Connectez-vous avec le nouveau mot de passe.",
    pwPanel: "Pour le changer, vous recevrez un code par email. Tous les appareils seront déconnectés.",
  },
  ar: {
    draft: "بيانات تجريبية (مسودة) — لا تُستعمل للعلاج الحقيقي",
    signupTitle: "إنشاء حساب", email: "البريد الإلكتروني", password: "كلمة المرور (8 أحرف على الأقل)",
    adult: "عمري 18 سنة أو أكثر.",
    consentText: "يحفظ صحتي معلوماتك الصحية (الملف والإجابات) مشفّرة، فقط لتقديم النصيحة لك. يمكنك حذف كل شيء في أي وقت.",
    consent: "أوافق على حفظ بياناتي الصحية.",
    disclaimerText: "صحتي خطوتك الأولى نحو الشعور بالتحسن، وليس بديلًا عن طبيبك. عندما يقول صحتي «استشر طبيبًا»، افعل ذلك.",
    disclaimer: "فهمت.",
    create: "إنشاء حسابي", haveAccount: "لدي حساب بالفعل", login: "تسجيل الدخول", loginTitle: "تسجيل الدخول",
    noAccount: "إنشاء حساب", logout: "خروج", home: "الرئيسية", addSelf: "إنشاء ملفي", addChild: "إضافة طفل",
    feelSick: "أشعر بالمرض", history: "السجل", edit: "تعديل", ageLabel: "العمر:", emailHelp: "عنوان مثل nom@exemple.com.", passwordHelp: "8 أحرف على الأقل.", nameHelp: "من حرفين إلى 80 حرفًا، دون أرقام.", dobSelfHelp: "ملفك الشخصي مخصص لمن بلغ 18 سنة أو أكثر.", dobChildHelp: "ملف الطفل مخصص لمن هم دون 18 سنة.",
    weightAdultHelp: "بين 30 و300 كغ.", weightChildHelp: "بين 8 و150 كغ.", heightAdultHelp: "بين 120 و230 سم.", heightChildHelp: "بين 50 و200 سم.", numberHelp: "اكتب رقمًا، مثلًا 3.", chooseHelp: "اختر إجابة.",
    answerFor: "أجب نيابة عن", passwordShort: "كلمة المرور", showPw: "إظهار", hidePw: "إخفاء", needDisc: "ضع علامة على «فهمت» للمتابعة.",
    consentTitle: "الموافقة على حفظ بياناتك الصحية", consentOn: "لقد وافقت. لسحب الموافقة، احذف حسابك: سيُمحى كل شيء.",
    deleteProfile: "حذف هذا الملف", deleteProfileHelp: "سيُحذف ملف {name} وجميع استشاراته نهائيًا.", deleteForGood: "حذف نهائي", and: "و",
    under2: "أقل من سنتين: سيوجهك صحتي إلى الطبيب.",
    expired: "استشارة بدأت في {d} لم تكتمل خلال 24 ساعة، فأُغلقت. يمكنك بدء استشارة جديدة.",
    profileTitle: "الملف الصحي", childProfileTitle: "ملف الطفل",
    fullName: "الاسم الكامل", dob: "تاريخ الميلاد", sex: "الجنس", female: "أنثى", male: "ذكر",
    weight: "الوزن (كغ)", height: "الطول (سم، اختياري)",
    sureWeight: "هل أنت متأكد من هذا الوزن؟", sureWeightHelp: "إذا لم تكن متأكدًا، سيستعمل صحتي الجرعة المخصصة لوزن أقل.",
    yes: "نعم", no: "لا", notSure: "لا أعرف", unsure: "لا أعرف",
    smoking: "التدخين", NEVER: "أبدًا", FORMER: "مدخن سابق", CURRENT: "يدخن حاليًا",
    alcohol: "الكحول", NONE: "أبدًا", OCCASIONAL: "أحيانًا", REGULAR: "بانتظام",
    pregnancy: "حامل؟", breastfeeding: "مرضعة؟",
    allergies: "الحساسية", conditions: "الأمراض المعروفة", medications: "الأدوية الحالية",
    none: "لا شيء", 
    find: { allergies: "ابحث عن حساسية (مثل: البيض، البنسلين)", conditions: "ابحث عن مرض (مثل: السكري، الربو)", medications: "ابحث عن دواء أو علامة تجارية (مثل: Doliprane)" },
    otherHint: "اكتب اسمًا ثم اختر الاقتراح الصحيح.", add: "إضافة", meant: "هل تقصد:", chooseOne: "اختر اقتراحًا أو احتفظ بنصك.", keepText: "الاحتفاظ بـ",
    notKnown: "غير معروف: لن يُقترح أي دواء.", notChecked: "معروف، لكن يجب أن يتحقق منه صيدلي: لن يُقترح أي دواء.",
    save: "حفظ", cancel: "إلغاء", back: "رجوع",
    beforeTitle: "قبل أن نبدأ", pregnantNow: "هل أنتِ حامل حاليًا؟",
    childWeightNow: "ما وزن الطفل اليوم (كغ)؟", newMeds: "هل تتناول دواءً جديدًا منذ المرة الماضية؟",
    updateProfile: "تحديث الملف", continue: "متابعة",
    describeTitle: "صف ما تشعر به", describeHelp: "مثال: «عندي وجيعة في القرجومة وسخانة من البارح».",
    describeHint: "لا تكتب أسماء أو عناوين أو أرقام هاتف.",
    send: "إرسال", skip: "تخطَّ — اطرح عليّ أسئلة",
    importantQ: "سؤال مهم", question: "سؤال", undo: "العودة إلى السؤال السابق",
    confirmTitle: "هل فهمنا جيدًا؟", confirmHelp: "أزل العلامة عمّا هو خطأ. لن تُستعمل إلا الإجابات المؤشَّر عليها.",
    confirm: "تأكيد", fallback: "لنمرّ ببعض الأسئلة.", probable: "السبب المحتمل", confidence: "الثقة", why: "لماذا", mentioned: "كتبت أيضًا:", mentionedDo: "أخذ صحتي ذلك في الحسبان في هذه النتيجة. إن كان صحيحًا فأضفه إلى الملف.", unexplained: "هذه النتيجة لا تفسّر:", unexplainedDo: "إذا كان ذلك يزعجك، فابدأ استشارة أخرى أو اسأل طبيبًا.",
    remedies: "علاجات طبيعية (جرّبها أولًا)", medicines: "أدوية بدون وصفة",
    excluded: "غير مقترحة لهذا الملف", followUp: "المتابعة",
    noMed: "ليس لدى صحتي دواء يقترحه هنا. اطلب نصيحة صيدلي.",
    noSafeMed: "لا يمكن اقتراح دواء آمن لهذا الملف. اطلب نصيحة صيدلي.",
    unchecked: "عناصر في الملف لم يتم التحقق منها:", weightUsed: "الوزن غير مؤكد: الجرعة هي جرعة وزن أقل (للسلامة).",
    stillLikely: "أسباب ما زالت محتملة", understood: "فهمت", newConsult: "العودة إلى الرئيسية",
    dangerTitle: "تنبيه", dangerContinue: "أواصل",
    historyTitle: "السجل", noHistory: "لا توجد استشارات بعد.", open: "فتح",
    statusIN_PROGRESS: "جارية", statusABANDONED: "منتهية الصلاحية", statusCOMPLETED: "مكتملة", statusAWAITING_ACK: "للقراءة",
    rtILLNESS: "نتيجة", rtUNCERTAIN: "غير مؤكدة", rtREFERRAL_AGE: "طبيب (العمر)", rtREFERRAL_OUT_OF_SCOPE: "طبيب",
    rtREFERRAL_FAILURE: "خطأ — طبيب", rtREFERRAL_DANGER: "حالة طارئة: اتصل بالإسعاف", resume: "متابعة",
    settings: "الإعدادات", deleteAccount: "حذف حسابي", deleteHelp: "ستُمحى كل بياناتك. أدخل كلمة المرور للتأكيد.",
    skipLink: "تخطَّ إلى المحتوى", brandLabel: "Sahti — الصفحة الرئيسية", menu: "القائمة", warning: "تنبيه", kg: "كغ",
    language: "اللغة", consentMissing: "موافقتك ضرورية لحفظ البيانات الصحية.", giveConsent: "أعطي موافقتي",
    dataVersion: "البيانات:", genericError: "خطأ تقني. حاول مرة أخرى.",
    netError: "انقطع الاتصال. إجاباتك محفوظة.", urgentHelp: "إذا كانت الحالة مستعجلة فلا تنتظر، اتصل بـ:",
    offlineTitle: "لا يوجد اتصال", retrying: "الاتصال ضعيف… إعادة المحاولة.", offline: "تعذر على صحتي الوصول إلى الخادم. ما زلت مسجلًا في حسابك.", retry: "إعادة المحاولة",
    listNeeded: "في كل قائمة، اختر عنصرًا واحدًا على الأقل أو ضع علامة على «لا شيء»:",
    completeProfile: "قبل المتابعة، أكمل هذا الملف:", resumeHint: "توجد استشارة لم تكتمل.",
    showMore: "عرض المزيد",
    emailUse: "تحقق منه جيدًا: هناك سيصلك رمز إذا نسيت كلمة المرور.",
    forgotPw: "نسيت كلمة المرور؟", resetTitle: "كلمة مرور جديدة",
    resetLead: "اكتب البريد الإلكتروني لحسابك، وسيصلك رمز عليه.", sendCode: "إرسال الرمز",
    codeSent: "إذا كان هناك حساب بهذا البريد، فقد أُرسل إليه الآن رمز صالح لمدة {n} دقيقة. انظر أيضًا في الرسائل غير المرغوب فيها.",
    codeOutbox: "نسخة تجريبية: لا يُرسل أي بريد. الرسالة موجودة في مجلد «outbox» بجانب قاعدة البيانات، على الحاسوب الذي يعمل عليه صحتي.",
    code: "الرمز الذي وصلك", codeHelp: "8 أرقام، مثل 12345678.", newPw: "كلمة المرور الجديدة (8 أحرف على الأقل)", changePw: "تغيير كلمة المرور",
    resendCode: "الحصول على رمز آخر", backToLogin: "الرجوع إلى تسجيل الدخول",
    pwChangedTitle: "تم تغيير كلمة المرور", pwChanged: "تم تسجيل الخروج من كل الأجهزة. سجّل الدخول بكلمة المرور الجديدة.",
    pwPanel: "لتغييرها، سيصلك رمز عبر البريد الإلكتروني. سيتم تسجيل الخروج من كل الأجهزة.",
  },
};

// Extra strings for the redesigned screens.
Object.assign(T.fr, {
  homeTitle: "Qui ne se sent pas bien ?", homeLead: "Choisissez la personne concernée.",
  you: "Vous", child: "Enfant",
  questionOf: "Question {n}", describeShort: "Avec vos mots",
  morning: "Matin", midday: "Midi", evening: "Soir", night: "Nuit",
  perDay: "{n} par jour", afterMeal: "après le repas", beforeMeal: "avant le repas", withMeal: "pendant le repas",
  confidenceCap: "Niveau de confiance de Sahti", notOffered: "Non proposés pour ce profil",
  emergencyTitle: "Danger", urgentTitle: "Attention",
  samu: "SAMU", civil: "Protection civile",
});
Object.assign(T.ar, {
  homeTitle: "من لا يشعر بخير؟", homeLead: "اختر الشخص المعني.",
  you: "أنت", child: "طفل",
  questionOf: "السؤال {n}", describeShort: "بكلماتك",
  morning: "صباحًا", midday: "ظهرًا", evening: "مساءً", night: "ليلًا",
  perDay: "{n} في اليوم", afterMeal: "بعد الأكل", beforeMeal: "قبل الأكل", withMeal: "مع الأكل",
  confidenceCap: "درجة ثقة صحتي", notOffered: "غير مقترحة لهذا الملف",
  emergencyTitle: "خطر", urgentTitle: "انتبه",
  samu: "الإسعاف", civil: "الحماية المدنية",
});

// ------------------------------------------------------------------ state and helpers
const store = {
  get(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } },
  set(k, v) { try { v === null ? sessionStorage.removeItem(k) : sessionStorage.setItem(k, v); } catch (e) { /* private mode */ } },
};
const S = { token: store.get("sahti.token"), refresh: store.get("sahti.refresh"), lang: store.get("sahti.lang") || "fr", me: null, dataStatus: null, seenDanger: [], route: "" };
const $app = document.getElementById("app");
/* French puts a space before ? ! : ; and inside « ». A no-break one, so that none of them starts or ends a line alone. */
const noOrphan = (s) => (S.lang === "fr" ? s.replace(/ ([?!:;»])/g, "\u00a0$1").replace(/« /g, "«\u00a0") : s);
const t = (k, vars) => {
  let s = (T[S.lang] && T[S.lang][k]) || T.fr[k] || k;
  if (vars) for (const [key, val] of Object.entries(vars)) s = s.replace("{" + key + "}", val);
  return typeof s === "string" ? noOrphan(s) : s;
};
const esc = (v) => noOrphan(String(v ?? "")).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
/* Day/month/year in the time zone of the phone, as dates are written in Tunisia; with `time`, the hour too. */
const fmtDate = (iso, time) => {
  const d = new Date(iso), two = (n) => String(n).padStart(2, "0");
  if (!iso || isNaN(d)) return "";
  return `${two(d.getDate())}/${two(d.getMonth() + 1)}/${d.getFullYear()}` + (time ? ` ${two(d.getHours())}:${two(d.getMinutes())}` : "");
};
const reduceMotion = () => window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const anim = () => window.gsap && !reduceMotion();

/* Icons: one stroke family (2px, round caps), drawn inline so nothing is fetched. */
const ICON = {
  home: '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
  out: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/>',
  alert: '<path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
  leaf: '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.5 19 2c1 2 2 4.2 2 8 0 5.5-4.8 10-10 10z"/><path d="M2 21c0-3 1.9-5.5 5.1-6.1"/>',
  pill: '<path d="M10.5 20.5a7 7 0 1 1-9.9-9.9l9.9-9.9a7 7 0 1 1 9.9 9.9z" transform="scale(.8) translate(3 3)"/><path d="M8.5 8.5l7 7"/>',
  ban: '<circle cx="12" cy="12" r="10"/><path d="M4.9 4.9l14.2 14.2"/>',
  back: '<path d="M15 18l-6-6 6-6"/>',
  clock: '<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
  sunrise: '<path d="M17 18a5 5 0 0 0-10 0"/><path d="M12 2v7"/><path d="M4.2 10.2l1.4 1.4"/><path d="M1 18h2"/><path d="M21 18h2"/><path d="M18.4 11.6l1.4-1.4"/><path d="M23 22H1"/><path d="M8 6l4-4 4 4"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="M4.9 4.9l1.4 1.4"/><path d="M17.7 17.7l1.4 1.4"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="M6.3 17.7l-1.4 1.4"/><path d="M19.1 4.9l-1.4 1.4"/>',
  sunset: '<path d="M17 18a5 5 0 0 0-10 0"/><path d="M12 9V2"/><path d="M4.2 10.2l1.4 1.4"/><path d="M1 18h2"/><path d="M21 18h2"/><path d="M18.4 11.6l1.4-1.4"/><path d="M23 22H1"/><path d="M16 5l-4 4-4-4"/>',
  moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
  phone: '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
};
const icon = (name, cls = "i") => `<svg class="${cls}${name === "back" ? " to-start" : ""}" viewBox="0 0 24 24" aria-hidden="true">${ICON[name]}</svg>`;

function setLang(lang) {
  S.lang = lang;
  store.set("sahti.lang", lang);
  document.documentElement.lang = lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.getElementById("draft-banner").textContent = t("draft");
  document.querySelector(".skip").textContent = t("skipLink");
  // what a screen reader says for the parts of the page that stay when the screen changes
  for (const [part, key] of [[".brand", "brandLabel"], ["#nav", "menu"], ["#draft-banner", "warning"]]) {
    document.querySelector(part).setAttribute("aria-label", t(key));
  }
}

/* Tokens (SRS SEC-01): the access token lasts 15 minutes; the refresh token gets a new pair and is then used up. */
function keepTokens(out) {
  S.token = out.accessToken; S.refresh = out.refreshToken;
  store.set("sahti.token", S.token); store.set("sahti.refresh", S.refresh);
}

let refreshing = null;   // one refresh at a time: a second use of the same refresh token would end the sign-in
function refreshTokens() {
  if (!refreshing) {
    const token = S.refresh;
    refreshing = fetch("/api/v1/auth/refresh", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refreshToken: token }) })
      .then(async (res) => {
        if (!res.ok) return false;
        const pair = await res.json();
        if (S.refresh !== token) return false;   // logged out meanwhile: the new pair must not sign the user in again
        keepTokens(pair);
        return true;
      })
      .catch(() => false)
      .finally(() => { refreshing = null; });
  }
  return refreshing;
}

/* Idempotency-Key (API-18, API-28, API-29): a UUID v4 that names one request. crypto.getRandomValues works without
   HTTPS, unlike crypto.randomUUID (the demo is also opened over plain http from a phone on the local network). */
function newKey() {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;   // version 4
  b[8] = (b[8] & 0x3f) | 0x80;   // RFC 4122 variant
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

/* One key per request on a screen: the same request sent again (a retry, or a second tap after a lost reply)
   carries the same key, so the server applies it once and sends the first reply again. */
function keyring() {
  const keys = new Map();
  return (request) => {
    const id = JSON.stringify(request);
    if (!keys.has(id)) keys.set(id, newKey());
    return keys.get(id);
  };
}

const RETRY_WAITS = [1000, 2000, 4000];   // SRS §14.3: up to 3 retries, after 1 s, 2 s and 4 s
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/* GET requests, and requests with an Idempotency-Key, are sent again when the network fails or the server answers
   with a 5xx: the server applies them once. Other requests are never repeated automatically. */
async function fetchRetrying(path, init, retry) {
  try {
    for (let attempt = 0; ; attempt++) {
      try {
        const res = await fetch("/api/v1" + path, init);
        if (!retry || res.status < 500 || attempt >= RETRY_WAITS.length) return res;
      } catch (ex) {   // no connection (E-NET-001)
        if (!retry || attempt >= RETRY_WAITS.length) {
          const err = new Error(t("netError"));
          err.code = "E-NET-001";
          throw err;
        }
      }
      netStatus(t("retrying"));   // at once: the retries last 7 seconds, and a silent button looks broken
      await sleep(RETRY_WAITS[attempt]);
    }
  } finally { netStatus(""); }
}
function netStatus(text) { const bar = document.getElementById("net"); bar.textContent = text; bar.hidden = !text; }

/* A reply that arrives after logging out is dropped: its screen would be drawn over the login page, with the names
   of the family. The promise stays pending, so the screen that was waiting for it never continues. */
let signIns = 0;   // changes at each logout
async function api(method, path, body, key, retried) {
  const mine = signIns;
  try {
    const data = await send(method, path, body, key, retried);
    return mine === signIns ? data : await new Promise(() => {});
  } catch (ex) {
    if (mine !== signIns) await new Promise(() => {});
    throw ex;
  }
}

/* What a screen reads before it is drawn. The last button pressed wins: when another screen was asked for meanwhile,
   the reply is dropped in the same way. The reply to an answer never is: it can hold a danger sign or the result. */
async function read(path) {
  const mine = NAV.visit;
  try {
    const data = await api("GET", path);
    return mine === NAV.visit ? data : await new Promise(() => {});
  } catch (ex) {
    if (mine !== NAV.visit) await new Promise(() => {});
    throw ex;
  }
}

async function send(method, path, body, key, retried) {
  const headers = { "Content-Type": "application/json", "Accept-Language": S.lang };   // errors in the screen's language, also before the sign-in
  if (S.token) headers.Authorization = "Bearer " + S.token;
  if (key) headers["Idempotency-Key"] = key;
  const init = { method, headers, body: body === undefined ? undefined : JSON.stringify(body) };
  const res = await fetchRetrying(path, init, method === "GET" || Boolean(key));
  if (res.status === 204) return {};
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error((data.error && data.error.message) || t("genericError"));
    err.code = data.error && data.error.code;
    err.fields = data.error && Array.isArray(data.error.details) ? data.error.details.map((d) => d.field) : [];
    err.status = res.status;
    if (err.code === "E-AUTH-001" && !path.startsWith("/auth/")) {
      if (!retried && S.refresh && await refreshTokens()) return send(method, path, body, key, true);
      logout();
    }
    throw err;
  }
  return data;
}

/* ------------------------------------------------------------------ navigation and transitions (pass 3)
   Every screen change goes through render(). It swaps the content synchronously (so event binding stays simple),
   moves focus to <main> for screen readers, and then plays a transition with a "ghost" copy of the old screen in
   #transition-layer, a portal outside <main>:
   - initial load and browser back/forward: no transition; back/forward restores the scroll position;
   - a click whose element has a twin on the next screen (data-flip-id): GSAP Flip morphs it into the new hero;
   - other navigations: desktop wipe (ghost clipped away upward, 520 ms), mobile short fade (220 ms);
   - consultation steps: a short forward slide;
   - reduced motion: instant swap.
   The new screen is interactive immediately; the ghost has pointer-events: none. */
const NAV = { kind: "initial", flip: null, popScroll: 0, applying: false, visit: 0 };   // visit: changes each time a screen is asked for
const DESKTOP = () => window.matchMedia("(min-width: 768px)").matches;

function currentPath() { return (location.hash || "#/").slice(1) || "/"; }

/* Record the screen in the history (hash routes, so hard refresh and deep links work with the server serving "/"). */
function setPath(path, { replace = false } = {}) {
  if (NAV.applying) return;
  NAV.visit++;
  if (currentPath() === path) return;
  if (NAV.kind === "pop") NAV.kind = "nav";   // another button was pressed before the screen of "back" had loaded
  const state = Object.assign({}, history.state, { scroll: window.scrollY });
  history.replaceState(state, "", location.hash || "#/");
  const method = replace || NAV.kind === "initial" ? "replaceState" : "pushState";
  history[method]({ path, scroll: 0 }, "", "#" + path);
}

/* Call before navigating from a click: the clicked element will morph into its twin on the next screen. */
function flipFrom(el) {
  if (!el || !window.Flip || reduceMotion()) return;
  NAV.flip = { id: el.dataset.flipId, state: Flip.getState(el) };
}

function render(html, opts = {}) {
  const kind = NAV.kind;
  NAV.kind = "nav";
  const layer = document.getElementById("transition-layer");
  const wasLanding = $app.classList.contains("landing");
  const canAnimate = anim() && kind === "nav" && !opts.landing && !wasLanding && $app.childElementCount > 0;
  let ghost = null;
  if (canAnimate) {
    ghost = $app.cloneNode(true);
    ghost.removeAttribute("id");
    ghost.querySelectorAll("[id]").forEach((n) => n.removeAttribute("id"));
    ghost.setAttribute("aria-hidden", "true");
    const r = $app.getBoundingClientRect();
    ghost.style.cssText = `position:absolute;left:${r.left}px;top:${r.top}px;width:${r.width}px;margin:0`;
    const sheet = document.createElement("div");   // full-width sheet so the wipe covers the whole viewport
    sheet.className = "ghost-sheet";
    sheet.appendChild(ghost);
    layer.replaceChildren(sheet);
    ghost = sheet;
  }
  teardownLanding();
  $app.classList.toggle("wide", !!opts.wide);
  $app.classList.toggle("landing", !!opts.landing);
  $app.innerHTML = html;
  $app.focus({ preventScroll: true });
  const y = kind === "pop" ? NAV.popScroll : 0;
  if (window.scrollY !== y) window.scrollTo(0, y);
  if (!canAnimate) {
    layer.replaceChildren(); NAV.flip = null;
    if (kind === "instant" && anim()) gsap.fromTo($app, { opacity: 0.4 }, { opacity: 1, duration: 0.15, ease: "power2.out", clearProps: "opacity" });
    return;
  }

  const flip = NAV.flip;
  NAV.flip = null;
  const twin = flip && $app.querySelector(`[data-flip-id="${flip.id}"]`);
  gsap.killTweensOf([$app, layer]);
  const done = () => layer.replaceChildren();
  if (twin) {   // shared element: the clicked card becomes the next screen's hero
    const g = ghost.querySelector(`[data-flip-id="${flip.id}"]`); if (g) g.style.visibility = "hidden";
    ghost.style.background = "transparent";
    gsap.to(ghost, { opacity: 0, duration: 0.25, ease: "power2.out", onComplete: done });
    Flip.from(flip.state, { targets: twin, duration: 0.75, ease: "power4.inOut", absolute: false, scale: true, zIndex: 30 });
    gsap.from([...$app.children].filter((c) => !c.contains(twin)), { opacity: 0, y: 16, duration: 0.6, ease: "expo.out", delay: 0.25, stagger: 0.05, clearProps: "opacity,transform" });
  } else if (opts.kind === "step") {   // inside a consultation: the next card slides in, the old one leaves
    const dir = S.lang === "ar" ? -1 : 1;
    ghost.style.background = "transparent";
    gsap.to(ghost, { x: -40 * dir, opacity: 0, duration: 0.4, ease: "power2.in", onComplete: done });
    gsap.from($app, { x: 40 * dir, opacity: 0, duration: 0.6, ease: "expo.out", delay: 0.12, clearProps: "opacity,transform" });
  } else if (DESKTOP()) {   // desktop: the old screen is wiped away upward over the new one
    gsap.fromTo(ghost, { clipPath: "inset(0 0 0% 0)" }, { clipPath: "inset(0 0 100% 0)", duration: 0.52, ease: "power4.inOut", onComplete: done });
    gsap.from($app, { y: 32, opacity: 0, duration: 0.7, ease: "expo.out", delay: 0.18, clearProps: "opacity,transform" });
  } else {   // mobile: a short fade, no full-screen wipe
    gsap.to(ghost, { opacity: 0, duration: 0.2, ease: "power2.out", onComplete: done });
    gsap.from($app, { opacity: 0, y: 10, duration: 0.3, ease: "power2.out", clearProps: "opacity,transform" });
  }
}

/* A screen that could not be read. No network, or the server is down: it says so and offers to try again, and the
   sign-in is kept. Anything else, such as a profile deleted on another device: the home screen. */
const unreachable = (ex) => !ex.status || ex.status >= 500;
function notOpened(ex) {
  if (!unreachable(ex)) { history.replaceState(history.state, "", "#/"); return home(); }   // "back" must not lead there again
  S.route = ""; if (S.me) mainNav(); else nav([[t("logout"), "logout", "out"]]);
  render(`<h1>${esc(t("offlineTitle"))}</h1><p class="lead">${esc(t("offline"))}</p>
    <div class="actions"><button class="btn lg" type="button" id="retry">${esc(t("retry"))}</button></div>`);
  const retry = document.getElementById("retry");
  retry.onclick = () => busy(retry, openCurrent);
}

/* Opens the screen of the address that is already there: it does not write the address again. */
function fromAddress(screen, ...args) {
  NAV.applying = true;
  try { return screen(...args); } finally { NAV.applying = false; }
}

/* Resolve a path to a screen (deep links, hard refresh, back/forward). */
async function applyPath(path) {
  const [, a, b, c] = path.split("/");
  const mine = ++NAV.visit;
  if (a === "reset") return fromAddress(reset);
  if (!S.token) return fromAddress(a === "login" ? login : signup);
  if (!S.me) {
    try { await loadMe(); } catch (ex) { if (mine === NAV.visit) throw ex; }
    if (mine !== NAV.visit) return;   // another address was asked for meanwhile
  }
  if (S.me.disclaimerVersionAcknowledged !== S.me.currentDisclaimerVersion) return disclaimerGate(openCurrent);
  if (a === "settings") return fromAddress(settings);
  if (a === "profile") return b === "new" ? fromAddress(profileEditor, null, c === "CHILD" ? "CHILD" : "SELF") : fromAddress(profileEditor, b);
  if (a === "history" && b) return fromAddress(historyList, b);
  if (a === "result" && b) return fromAddress(resultScreen, b);
  if (a === "start" && b) {
    const p = (await read("/profiles")).items.find((x) => x.profileId === b);
    return p ? fromAddress(beforeWeStart, p) : fromAddress(home);
  }
  if (a === "consult" && b) {
    const s = await read("/consultations/" + b);
    if (s.status === "IN_PROGRESS") { S.seenDanger = (s.step.dangerNotice && s.step.dangerNotice.signCodes) || []; return fromAddress(s.step.canDescribe ? describe : next, b, s.step); }
    return s.status === "ABANDONED" ? fromAddress(home) : fromAddress(resultScreen, b);
  }
  return fromAddress(home);
}

/* Keep the current entry's scroll position up to date, so back/forward can restore it (debounced, no layout reads). */
let scrollSave = 0;
window.addEventListener("scroll", () => {
  clearTimeout(scrollSave);
  scrollSave = setTimeout(() => history.replaceState(Object.assign({}, history.state, { scroll: window.scrollY }), ""), 150);
}, { passive: true });

window.addEventListener("popstate", (e) => {
  clearTimeout(scrollSave);
  NAV.kind = "pop";
  NAV.popScroll = (e.state && e.state.scroll) || 0;
  closeModal();   // the browser's back button leaves the screen that the window was about
  applyPath(currentPath()).catch(notOpened);
});

/* §14.2 / US-10: the message in the user's language and, for a refused field, its name in that language too. The
   server's detail and issues are technical English, so they are never shown. A field the user does not fill in
   (Idempotency-Key, body…) has no name here and is left out. */
const FIELD_LABEL = {
  email: "email", password: "password", newPassword: "newPw", code: "code", fullName: "fullName", dateOfBirth: "dob", sex: "sex", weightKg: "weight",
  heightCm: "height", weightUncertain: "sureWeight", smokingStatus: "smoking", alcoholUse: "alcohol",
  pregnancyStatus: "pregnancy", pregnancyReconfirmed: "pregnantNow", breastfeedingStatus: "breastfeeding",
  allergies: "allergies", conditions: "conditions", medications: "medications",
};
function showError(el, err) {
  const box = typeof el === "string" ? document.querySelector(el) : el;
  if (!box) return;
  const keys = (err.fields || []).map((f) => FIELD_LABEL[String(f).split(".")[0]]).filter(Boolean);
  const names = [...new Set(keys)].map((k) => t(k));
  box.textContent = err.message + (names.length ? ` (${names.join(S.lang === "ar" ? "، " : ", ")})` : "");
}

/* Buttons show they are working while a request runs (no double submits). */
/* SCR-05: the problem is written under its field, with what is accepted (§8.5), and the first one gets the focus.
   Returns false when no field of the screen is concerned. */
const FIELD_INPUT = { password: "pw", newPassword: "pw", dateOfBirth: "dob", weightKg: "weight", heightCm: "height", pregnancyStatus: "pregnancy", breastfeedingStatus: "breastfeeding" };
function showFieldErrors(fields, help) {
  document.querySelectorAll(".field-error").forEach((e) => e.remove());
  document.querySelectorAll("[aria-invalid]").forEach((e) => { e.removeAttribute("aria-invalid"); });
  const inputs = fields.map((f) => [f, document.getElementById(FIELD_INPUT[f] || f)]).filter(([, el]) => el);
  for (const [f, el] of inputs) {
    el.setAttribute("aria-invalid", "true");
    const note = document.createElement("p");
    note.className = "error field-error"; note.textContent = help(f);
    (el.closest(".pw") || el).after(note);
    el.addEventListener("input", () => { el.removeAttribute("aria-invalid"); note.remove(); }, { once: true });
  }
  if (inputs.length) { inputs[0][1].focus({ preventScroll: true }); inputs[0][1].scrollIntoView({ block: "center" }); }
  return inputs.length > 0;
}

/* A number as people type it here: « 18,5 », 18.5 or ١٨٫٥. Not a number field of the browser: in a Chrome set to English
   it turns « 18,5 » into 185 without a word, and drops Arabic digits. An empty field gives null; a text that is not a
   number is sent as it is, so that the server refuses it: it is never guessed (the weight chooses the dose). */
function typedNumber(id) {
  const typed = document.getElementById(id).value.trim();
  const plain = typed.replace(/[٠-٩]/g, (d) => d.charCodeAt(0) - 0x660).replace(/[,٫]/, ".");
  if (typed === "") return null;
  return /^\d+(\.\d+)?$/.test(plain) ? Number(plain) : typed;
}
const withComma = (n) => String(n ?? "").replace(".", ",");
const NUMBER_FIELD = 'type="text" maxlength="8" autocomplete="off" class="num"';

async function busy(btn, fn) {
  if (btn) { btn.setAttribute("aria-busy", "true"); btn.disabled = true; }
  try { return await fn(); } finally { if (btn && btn.isConnected) { btn.removeAttribute("aria-busy"); btn.disabled = false; } }
}

function nav(items) {
  document.getElementById("nav").innerHTML = items.map(([label, fn, ic]) =>
    `<button type="button" data-nav="${fn}" class="${fn}" ${S.route === fn ? 'aria-current="page"' : ""}>${icon(ic)}<span class="lbl">${esc(label)}</span></button>`).join("");
  document.querySelectorAll("[data-nav]").forEach((b) => b.addEventListener("click", () => ROUTES[b.dataset.nav]()));
}

function logout() {
  if (S.token || S.refresh) {   // the refresh token ends the sign-in even when the access token has expired
    const headers = { "Content-Type": "application/json" };
    if (S.token) headers.Authorization = "Bearer " + S.token;
    fetch("/api/v1/auth/logout", { method: "POST", headers, body: JSON.stringify({ refreshToken: S.refresh }) }).catch(() => {});
  }
  endSession();
  ROUTES.login();
}

function endSession() {
  signIns++;
  closeModal();
  S.token = null; S.refresh = null; S.me = null;
  store.set("sahti.token", null); store.set("sahti.refresh", null);
  hideDanger();
}

function hideDanger() { document.getElementById("danger-banner").hidden = true; }

function telLinks() {
  return `<div class="tel"><a href="tel:190"><b class="num">190</b><span>${esc(t("samu"))}</span></a><a href="tel:198"><b class="num">198</b><span>${esc(t("civil"))}</span></a></div>`;
}

function dangerHtml(notice, titleId) {
  if (!notice) return "";
  const em = notice.level === "EMERGENCY";
  return `<div class="alert ${em ? "emergency" : "urgent"}" role="alert">${icon("alert")}
    <div style="flex:1"><span class="title" ${titleId ? `id="${titleId}"` : ""}>${esc(t(em ? "emergencyTitle" : "urgentTitle"))}</span>${esc(notice.message)}${(notice.signMessages || []).length
    ? `<ul class="signs">${notice.signMessages.map((m) => `<li>${esc(m)}</li>`).join("")}</ul>` : ""}${em ? telLinks() : ""}</div></div>`;
}

/* The danger notice stays on every later screen (FR-18): a sticky banner, plus a one-time
   interstitial when a new sign is found. It can't be dismissed for the rest of the consultation. */
function showDanger(notice) {
  const banner = document.getElementById("danger-banner");
  if (!notice) { banner.hidden = true; return Promise.resolve(); }
  banner.innerHTML = `<div class="inner">${icon("alert")}<span style="flex:1">${esc(notice.message)}</span>${notice.level === "EMERGENCY"
    ? `<a href="tel:190" class="num">190</a><a href="tel:198" class="num">198</a>` : ""}</div>`;
  banner.hidden = false;
  const fresh = (notice.newSigns || []).filter((c) => !S.seenDanger.includes(c));
  if (!fresh.length) return Promise.resolve();
  S.seenDanger.push(...fresh);
  return new Promise((resolve) => {
    const modal = document.getElementById("modal");
    const card = modal.querySelector(".modal-card");
    card.innerHTML = dangerHtml(notice, "modal-title") + `<button class="btn block lg" id="danger-ok">${esc(t("dangerContinue"))}</button>`;
    modal.hidden = false;
    behindModal(true);
    // opacity and not autoAlpha: a hidden button cannot take the focus
    if (anim()) gsap.fromTo(card, { scale: 0.94, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.3, ease: "back.out(1.6)" });
    document.getElementById("danger-ok").focus();
    document.getElementById("danger-ok").onclick = () => { closeModal(); resolve(); };
  });
}

/* While the window is open, the rest of the page can be neither clicked nor reached with the keyboard. */
function behindModal(on) { document.querySelectorAll(".skip, .topbar, #danger-banner, #app").forEach((e) => { e.inert = on; }); }
function closeModal() { document.getElementById("modal").hidden = true; behindModal(false); }

function langSwitch() {
  return `<div class="lang-switch" role="group" aria-label="${esc(t("language"))}">
    <button type="button" class="btn ${S.lang === "fr" ? "" : "secondary"}" data-lang="fr" lang="fr" aria-pressed="${S.lang === "fr"}">Français</button>
    <button type="button" class="btn ${S.lang === "ar" ? "" : "secondary"}" data-lang="ar" lang="ar" aria-pressed="${S.lang === "ar"}">العربية</button></div>`;
}

function bindLang(redraw) {
  document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", async () => {
    const inForm = Boolean(b.closest("form"));
    setLang(b.dataset.lang);
    document.documentElement.classList.add("intro-done");   // the page entrance never replays on a language switch
    NAV.kind = "instant";
    const here = NAV.visit;
    if (S.token) { try { await api("PATCH", "/me", { language: S.lang }); } catch (e) { /* shown on next call */ } }
    if (here === NAV.visit) redraw(inForm);   // not over a screen opened meanwhile
  }));
}

// ------------------------------------------------------------------ SCR-02 sign-up / SCR-03 login — the landing
/* "La boîte et la notice" (design-system/MASTER.md). Logged-out visitors see five chapters:
   1 the box on stage · 2 the box opens and its notice unfolds (pinned, scrubbed: the signature moment)
   3 night statement + the dose label · 4 the danger promise · 5 the form, then the wordmark.
   Lenis smooths scrolling on this page only. Reduced motion: no pin, no rotation, plain fades. */
Object.assign(T.fr, {
  heroL1: "Le bon remède.", heroL2: "La bonne dose.", heroL3: "Pour vous.",
  heroLead: "Décrivez ce que vous ressentez, en français ou en arabe. Sahti pose les bonnes questions, puis vous donne la notice qui correspond à votre profil : remèdes naturels d'abord, médicaments sans ordonnance à la dose exacte ensuite.",
  heroCta: "Créer mon compte", heroLogin: "Se connecter", openNotice: "Ouvrir la notice",
  readNotice: "Lisez attentivement cette notice", stamp: "PHARMACIE DE POCHE · صيدلية في جيبك · SAHTI · ",
  noticeTitle: "Une notice écrite pour vous",
  leaf1T: "Dites-le avec vos mots", leaf1D: "Sahti comprend, puis vous demande de confirmer. Rien n'est utilisé sans votre accord.",
  leaf2T: "Quelques questions", leaf2D: "Une à la fois. Les questions de sécurité passent toujours en premier.",
  leaf3T: "La dose exacte", leaf3D: "Le bon médicament pour votre profil, à quel moment de la journée, et pendant combien de jours.",
  saidText: "Mal à la gorge et fièvre depuis hier, je ne tousse pas",
  st1: "Remèdes d'abord.", st2: "Médicaments ensuite.", st3: "Jamais au hasard.",
  nightLead: "Chaque médicament est vérifié contre vos allergies, vos maladies et vos traitements. Chaque dose vient d'une bande d'âge et de poids — jamais d'un calcul. Pour un enfant au poids incertain, Sahti prend la bande la plus basse.",
  signalTitle: "Si c'est grave, Sahti vous le dit tout de suite.",
  signalLead: "Difficulté à respirer, nuque raide, sang vomi : si un signe peut mettre la vie en danger, Sahti s'arrête et vous donne les numéros d'urgence, sans médicament. Pour les autres signes, un avertissement reste à l'écran jusqu'au résultat.",
  joinTitle: "Commencez votre première consultation", joinLead: "Le compte garde, chiffrés, les profils de santé de votre famille.",
  f1k: "Langues", f1v: "Français et arabe, de droite à gauche", f2k: "Profils", f2v: "Vous et vos enfants, chacun avec son poids et ses traitements",
  f3k: "Données", f3v: "Chiffrées, supprimables à tout moment", f4k: "Démo", f4v: "20 maladies courantes, données non validées",
});
Object.assign(T.ar, {
  heroL1: "العلاج المناسب.", heroL2: "الجرعة الصحيحة.", heroL3: "لك أنت.",
  heroLead: "صف ما تشعر به بالفرنسية أو بالعربية. يطرح صحتي الأسئلة الصحيحة، ثم يعطيك النشرة المناسبة لملفك: العلاجات الطبيعية أولًا، ثم أدوية بدون وصفة بالجرعة الدقيقة.",
  heroCta: "إنشاء حسابي", heroLogin: "تسجيل الدخول", openNotice: "افتح النشرة",
  readNotice: "اقرأ هذه النشرة بعناية", stamp: "PHARMACIE DE POCHE · صيدلية في جيبك · SAHTI · ",
  noticeTitle: "نشرة مكتوبة لك",
  leaf1T: "قلها بكلماتك", leaf1D: "يفهم صحتي، ثم يطلب منك التأكيد. لا يُستعمل شيء دون موافقتك.",
  leaf2T: "بعض الأسئلة", leaf2D: "سؤال واحد في كل مرة. أسئلة السلامة تأتي دائمًا أولًا.",
  leaf3T: "الجرعة الدقيقة", leaf3D: "الدواء المناسب لملفك، وفي أي وقت من اليوم، ولكم يومًا.",
  saidText: "عندي وجيعة في القرجومة وسخانة من البارح",
  st1: "العلاجات أولًا.", st2: "ثم الأدوية.", st3: "لا شيء بالصدفة.",
  nightLead: "يُفحص كل دواء مقابل حساسيتك وأمراضك وأدويتك. كل جرعة تأتي من فئة عمر ووزن — لا من حساب. للطفل الذي لا يُعرف وزنه بدقة، يأخذ صحتي الفئة الأدنى.",
  signalTitle: "إذا كان الأمر خطيرًا، يخبرك صحتي فورًا.",
  signalLead: "صعوبة في التنفس، تصلب الرقبة، تقيؤ الدم: إذا كانت العلامة قد تهدد الحياة، يتوقف صحتي ويعطيك أرقام الطوارئ، بلا أي دواء. وللعلامات الأخرى، يبقى تنبيه على الشاشة حتى النتيجة.",
  joinTitle: "ابدأ استشارتك الأولى", joinLead: "يحفظ الحساب الملفات الصحية لعائلتك مشفّرة.",
  f1k: "اللغات", f1v: "الفرنسية والعربية، من اليمين إلى اليسار", f2k: "الملفات", f2v: "أنت وأطفالك، لكل واحد وزنه وأدويته",
  f3k: "البيانات", f3v: "مشفّرة، ويمكن حذفها في أي وقت", f4k: "تجريبي", f4v: "20 مرضًا شائعًا، بيانات غير معتمدة",
});

const L = { lenis: null, mm: null, tick: null, idle: null, onMove: null };

function teardownLanding() {
  if (L.mm) { L.mm.revert(); L.mm = null; }
  if (L.idle) { L.idle.kill(); L.idle = null; }
  if (L.onMove) { window.removeEventListener("pointermove", L.onMove); L.onMove = null; }
  if (L.tick && window.gsap) { gsap.ticker.remove(L.tick); L.tick = null; }
  if (L.lenis) { L.lenis.destroy(); L.lenis = null; }
  document.body.classList.remove("is-landing");
}

const ar = () => S.lang === "ar";

function boxHtml(cls = "") {
  return `<div class="box3d ${cls}" aria-hidden="true">
    <div class="face front"><div class="box-cross"></div><div class="box-name">Sahti<small>صحتي</small></div>
      <div><div class="mono" style="font-size:.75rem">${esc(ar() ? "نشرة شخصية · FR / AR" : "Notice personnelle · FR / AR")}</div>
      <div class="box-meta"><span>LOT 2026·11</span><span>${esc(ar() ? "تجريبي" : "DÉMO")}</span></div></div></div>
    <div class="face back"></div>
    <div class="face side right"><span class="side-label">${esc(ar() ? "بيانات تجريبية" : "Données de démonstration")}</span></div>
    <div class="face side left"></div>
    <div class="face cap bottom"></div>
    <div class="face cap inside"></div>
    <div class="face lid"></div>
  </div>`;
}

function stampHtml() {
  return `<div class="stamp" aria-hidden="true"><svg viewBox="0 0 140 140">
    <defs><path id="ring" d="M70,70 m-56,0 a56,56 0 1,1 112,0 a56,56 0 1,1 -112,0"/></defs>
    <g class="ring"><text><textPath href="#ring">${esc(t("stamp"))}</textPath></text></g>
    <rect x="58" y="44" width="24" height="52" fill="#00A651"/><rect x="44" y="58" width="52" height="24" fill="#00A651"/></svg></div>`;
}

function leafletHtml() {
  const strip = MOMENTS.map(([, key], i) => `<span class="${i < 3 ? "on" : ""}">${esc(t(key))}</span>`).join("");
  const ok = ar() ? ["ألم في الحلق: نعم", "حمى: نعم", "المدة: يوم واحد"] : ["Mal de gorge : oui", "Fièvre : oui", "Durée : 1 jour"];
  return `<div class="leaflet">
    <article class="leaf" data-leaf="0"><span class="mono">${esc(ar() ? "الخطوة 1 / 3" : "Étape 1 / 3")}</span><h3>${esc(t("leaf1T"))}</h3><p>${esc(t("leaf1D"))}</p>
      <div class="ui"><div class="said"><span class="typed" data-text="${esc(t("saidText"))}">${esc(t("saidText"))}</span><span class="caret" aria-hidden="true"></span></div>
      <ul class="ok">${ok.map((x) => `<li>${icon("check")}${esc(x)}</li>`).join("")}</ul></div></article>
    <article class="leaf" data-leaf="1"><span class="mono">${esc(ar() ? "الخطوة 2 / 3" : "Étape 2 / 3")}</span><h3>${esc(t("leaf2T"))}</h3><p>${esc(t("leaf2D"))}</p>
      <div class="ui"><p class="q">${esc(ar() ? "هل تشعر بألم عند البلع؟" : "Avez-vous mal en avalant ?")}</p>
      <div class="opts"><span class="on">${esc(t("yes"))}</span><span>${esc(t("no"))}</span><span>${esc(t("unsure"))}</span></div></div></article>
    <article class="leaf" data-leaf="2"><span class="mono">${esc(ar() ? "الخطوة 3 / 3" : "Étape 3 / 3")}</span><h3>${esc(t("leaf3T"))}</h3><p>${esc(t("leaf3D"))}</p>
      <div class="ui mini-dose"><span class="mono">${esc(ar() ? "باراسيتامول 500 ملغ" : "Paracétamol 500 mg")}</span>
      <div class="amount">${esc(ar() ? "قرصان" : "2 comprimés")}</div><span class="mono">${esc(ar() ? "3 مرات / يوم · بعد الأكل · 3 أيام كحد أقصى" : "3× / jour · après le repas · max 3 j")}</span>
      <div class="strip">${strip}</div></div></article>
  </div>`;
}

function doseShowcase() {
  return `<article class="dose-label" aria-label="${esc(ar() ? "مثال على بطاقة الجرعة" : "Exemple d'étiquette de dose")}"><header><h3>Paracétamol 500 mg</h3>
    <div><span class="amount">${esc(ar() ? "قرصان" : "2 comprimés")}</span> <span class="per">· ${esc(t("perDay", { n: counted(3, "times") }))} · ${esc(t("afterMeal"))}</span></div></header>
    <div class="day-strip">${MOMENTS.map(([, key, ic], i) => `<div class="slot ${i < 3 ? "on" : ""}">${icon(ic)}<span>${esc(t(key))}</span><span class="pill" aria-hidden="true"></span></div>`).join("")}</div>
    <footer><span>${esc(ar() ? "6 ساعات على الأقل بين جرعتين · 3 أيام كحد أقصى" : "au moins 6 h entre deux prises · 3 jours maximum")}</span></footer></article>`;
}

function heroHtml(isLogin) {
  return `
  <section class="chapter hero2" aria-labelledby="hero-title">
    <div class="wrap hero2-grid">
      <div>
        <h1 id="hero-title"><span class="ln">${esc(t("heroL1"))}</span> <span class="ln">${esc(t("heroL2"))}</span> <span class="ln g">${esc(t("heroL3"))}</span></h1>
        <p class="lede">${esc(t("heroLead"))}</p>
        <div class="cta"><button type="button" class="btn lg" id="go-join">${esc(t(isLogin ? "login" : "heroCta"))}</button>
          <button type="button" class="btn lg secondary" id="go-notice">${esc(t("openNotice"))}</button></div>
      </div>
      <div class="stage">${stampHtml()}${boxHtml("hero-box")}<div class="shadow3d"></div></div>
    </div>
    <div class="wrap"><div class="hero2-foot"><span class="mono">${esc(t("readNotice"))}</span><span class="mono scroll-cue"><i aria-hidden="true"></i>${esc(t("openNotice"))}</span></div></div>
  </section>`;
}

function restHtml(formHtml) {
  return `
  <section class="chapter notice-ch" id="notice" aria-labelledby="notice-title">
    <div class="notice-pin">
      <div class="notice-head"><span class="mono">${esc(ar() ? "نشرة · Notice" : "Notice · نشرة")}</span><h2 id="notice-title">${esc(t("noticeTitle"))}</h2></div>
      <div class="notice-stage">${boxHtml("notice-box")}${leafletHtml()}</div>
    </div>
  </section>

  <section class="chapter night" aria-labelledby="st-title">
    <div class="wrap">
      <div><h2 id="st-title" class="statement"><span>${esc(t("st1"))}</span><span>${esc(t("st2"))}</span><span class="c">${esc(t("st3"))}</span></h2>
        <p class="lede">${esc(t("nightLead"))}</p></div>
      <div class="dose-stage">${doseShowcase()}<p class="mono mono-meta">${esc(ar() ? "مثال · بيانات تجريبية" : "Exemple · données de démonstration")}</p></div>
    </div>
  </section>

  <section class="chapter signal" aria-labelledby="sig-title">
    <div class="wrap">
      <div><h2 id="sig-title">${esc(t("signalTitle"))}</h2><p class="lede">${esc(t("signalLead"))}</p></div>
      <div class="numbers"><a href="tel:190"><b class="num">190</b><span class="mono">SAMU</span></a><a href="tel:198"><b class="num">198</b><span class="mono">${esc(t("civil"))}</span></a></div>
    </div>
  </section>

  <section class="chapter join2" id="join" aria-labelledby="join-title">
    <div class="wrap">
      <div><h2 id="join-title">${esc(t("joinTitle"))}</h2><p class="lede">${esc(t("joinLead"))}</p>
        <ul class="facts">${[1, 2, 3, 4].map((n) => `<li><span class="mono">${esc(t("f" + n + "k"))}</span><span>${esc(t("f" + n + "v"))}</span></li>`).join("")}</ul></div>
      ${formHtml}
    </div>
    <div class="wrap wordmark"><div class="big" aria-hidden="true"><span>Sahti</span><span>صحتي</span></div>
      <div class="foot"><span>${esc(t("disclaimerText"))}</span><span class="mono">${esc(t("draft"))}</span></div></div>
  </section>`;
}

/* `toForm`: opened from another form or from a link that names it, so the form is shown, not the top of the page. The
   email already typed follows. */
function landing(formHtml, bindForm, isLogin, toForm) {
  S.route = isLogin ? "login" : "signup";
  const typed = (document.getElementById("email") || {}).value || "";
  setPath(isLogin ? "/login" : "/signup", { replace: true });
  /* First load in French: index.html already painted the hero (no JS needed for LCP). Keep that node, only update
     the button labels, and append the other chapters after it, so the browser does not repaint the LCP element. */
  const ssr = $app.querySelector(".hero2[data-ssr]");
  if (ssr && NAV.kind === "initial" && S.lang === "fr") {
    NAV.kind = "nav";
    teardownLanding();
    $app.classList.add("landing");
    [...$app.children].forEach((el) => { if (el !== ssr) el.remove(); });
    ssr.removeAttribute("data-ssr");
    ssr.querySelector("#go-join").textContent = t(isLogin ? "login" : "heroCta");
    ssr.insertAdjacentHTML("afterend", restHtml(formHtml));
  } else {
    render(heroHtml(isLogin) + restHtml(formHtml), { landing: true });
  }

  document.body.classList.add("is-landing");
  document.getElementById("nav").innerHTML = `<div class="nav-lang" role="group" aria-label="${esc(t("language"))}">
    <button type="button" data-lang="fr" lang="fr" aria-pressed="${S.lang === "fr"}">FR</button><button type="button" data-lang="ar" lang="ar" aria-pressed="${S.lang === "ar"}">عربي</button></div>
    <button type="button" class="nav-login" id="nav-other">${esc(t(isLogin ? "noAccount" : "heroLogin"))}</button>`;
  bindLang((inForm) => (isLogin ? login : signup)(inForm));
  const scrollToEl = (el, then) => {
    if (L.lenis) L.lenis.scrollTo(el, { duration: 1.4, onComplete: then }); else { el.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth" }); if (then) setTimeout(then, reduceMotion() ? 0 : 900); }
  };
  // On a phone the form comes under a list of facts: go to the form itself, not to the top of the chapter.
  const joinTarget = () => {
    const chapter = document.getElementById("join"), form = document.getElementById("email").closest("form");
    return form.getBoundingClientRect().top - chapter.getBoundingClientRect().top > innerHeight * 0.4 ? form : chapter;
  };
  document.getElementById("go-join").onclick = () => scrollToEl(joinTarget(), () => document.getElementById("email").focus({ preventScroll: true }));
  document.getElementById("go-notice").onclick = () => scrollToEl(document.getElementById("notice"));
  document.getElementById("nav-other").onclick = () => (isLogin ? signup : login)(true);
  bindForm();
  const email = document.getElementById("email");
  if (typed) email.value = typed;
  if (toForm) {
    joinTarget().scrollIntoView({ behavior: "auto" });
    (email.value ? document.getElementById("pw") : email).focus({ preventScroll: true });
  }
  startLandingMotion();
}

/* app.js runs before the animation libraries (so the first screen paints early); motion starts once they are in. */
function whenMotionReady(fn) {
  if (window.gsap) return fn();
  document.addEventListener("DOMContentLoaded", fn, { once: true });
}

function startLandingMotion() {
  whenMotionReady(runLandingMotion);
}

function runLandingMotion() {
  const g = window.gsap;
  if (!g || !$app.classList.contains("landing")) return;
  g.registerPlugin(window.ScrollTrigger);
  L.mm = g.matchMedia();
  L.mm.add({ reduce: "(prefers-reduced-motion: reduce)", desktop: "(min-width: 768px) and (min-height: 640px) and (prefers-reduced-motion: no-preference)", mobile: "(max-width: 767px) and (prefers-reduced-motion: no-preference), (max-height: 639px) and (prefers-reduced-motion: no-preference)" }, (ctx) => {
    const { reduce, desktop } = ctx.conditions;
    if (reduce) return undefined;   // no pin, no rotation, no smooth scroll; the hero is static
    if (window.Lenis) {
      L.lenis = new Lenis({ autoRaf: false, lerp: 0.1 });
      L.lenis.on("scroll", ScrollTrigger.update);
      L.tick = (time) => L.lenis && L.lenis.raf(time * 1000);
      g.ticker.add(L.tick);
      g.ticker.lagSmoothing(0);
    }

    // Chapter 1 — the entrance is pure CSS (index.html critical styles), so the hero paints without JS.
    // GSAP takes over the box only after its CSS entrance has finished, from the same end values.
    const box = $app.querySelector(".hero-box");
    const takeOver = () => {
      if (!box.isConnected || !L.mm) return;
      L.mm.add("(prefers-reduced-motion: no-preference)", () => {
        box.style.animation = "none";
        g.set(box, { rotateX: -14, rotateY: -32 });
        L.idle = g.to(box, { rotateY: -46, duration: 4, ease: "sine.inOut", yoyo: true, repeat: -1 });
        const tiltX = g.quickTo(box, "rotateX", { duration: 0.8, ease: "power3.out" });
        L.onMove = (e) => { tiltX(-14 + (e.clientY / innerHeight - 0.5) * -10); };
        window.addEventListener("pointermove", L.onMove, { passive: true });
        g.to(box, { y: 120, rotateY: -70, opacity: 0, ease: "none", scrollTrigger: { trigger: ".hero2", start: "top top", end: "bottom top", scrub: 1 } });
      });
    };
    if (box && box.getAnimations().length) box.addEventListener("animationend", takeOver, { once: true }); else if (box) takeOver();
    g.to(".stamp .ring", { rotate: 360, ease: "none", scrollTrigger: { trigger: ".hero2", start: "top top", end: "bottom top", scrub: 1 } });

    // Chapter 2 — the signature moment: the box opens and its notice unfolds, one panel per beat.
    const leaves = g.utils.toArray(".leaf");
    if (desktop) {
      const dir = ar() ? -1 : 1;
      g.set(".notice-box", { rotateX: -16, rotateY: -24 * dir, scale: 0.9 });
      g.set(leaves[1], { transformOrigin: ar() ? "right center" : "left center", rotateY: -178 * dir });
      g.set(leaves[2], { transformOrigin: ar() ? "right center" : "left center", rotateY: 178 * dir });
      g.set(".leaflet", { y: 40, scale: 0.55, opacity: 0, xPercent: 33 * dir });
      const tl = g.timeline({ defaults: { ease: "none" }, scrollTrigger: { trigger: ".notice-pin", start: "top top", end: "+=360%", pin: true, scrub: 1, anticipatePin: 1 } });
      tl.to(".notice-box", { rotateY: 0, rotateX: -22, scale: 1, duration: 1 })
        .to(".notice-box .lid", { rotateX: 230, duration: 0.8 }, ">-0.2")
        .to(".leaflet", { opacity: 1, y: -60, scale: 0.62, duration: 0.8 }, ">-0.1")
        .to(".notice-box", { y: 260, scale: 0.8, opacity: 0, duration: 1 }, ">")
        .to(".leaflet", { y: 30, scale: 1, duration: 1 }, "<")
        .add(() => typeText(), "<")
        .to(leaves[1], { rotateY: 0, duration: 1.2 }, ">")
        .to(".leaflet", { xPercent: 0, duration: 1.2 }, "<")
        .to(leaves[2], { rotateY: 0, duration: 1.2 }, ">")
        .to({}, { duration: 0.6 });
    } else {
      leaves.forEach((leaf) => g.from(leaf, { y: 50, opacity: 0, duration: 0.9, ease: "power3.out", scrollTrigger: { trigger: leaf, start: "top 85%", onEnter: () => leaf.dataset.leaf === "0" && typeText() } }));
    }

    // Chapter 3 — the statement is printed line by line; the dose label's day strip lights up.
    g.from(".statement span", { yPercent: 100, opacity: 0, duration: 1, ease: "expo.out", stagger: 0.12, scrollTrigger: { trigger: ".night", start: "top 70%" } });
    const slots = $app.querySelectorAll(".dose-stage .slot.on");
    g.from(".dose-stage .dose-label", { rotateX: 24, y: 60, opacity: 0, transformPerspective: 900, duration: 1.1, ease: "expo.out", scrollTrigger: { trigger: ".dose-stage", start: "top 80%" } });
    g.from(slots, { backgroundColor: "rgba(226,243,232,0)", duration: 0.5, stagger: 0.28, ease: "power2.out", scrollTrigger: { trigger: ".dose-stage", start: "top 65%" } });
    g.from(".dose-stage .slot.on .pill", { scale: 0, duration: 0.45, stagger: 0.28, ease: "power3.out", scrollTrigger: { trigger: ".dose-stage", start: "top 65%" } });

    // Chapter 4 — the numbers rise; Chapter 5 — the wordmark slides in.
    g.from(".numbers b", { yPercent: 60, opacity: 0, duration: 1, ease: "expo.out", stagger: 0.12, scrollTrigger: { trigger: ".signal", start: "top 70%" } });
    g.from(".wordmark .big span", { yPercent: 40, opacity: 0, duration: 1.2, ease: "expo.out", stagger: 0.1, scrollTrigger: { trigger: ".wordmark", start: "top 90%" } });
    return () => { g.set(".box3d, .leaf, .leaflet", { clearProps: "all" }); };
  });
}

function typeText() {
  const el = $app.querySelector(".typed");
  if (!el || !window.gsap) return;
  const full = el.dataset.text;
  const o = { n: 0 };
  gsap.to(o, { n: full.length, duration: 1.4, ease: "none", onUpdate: () => { el.textContent = full.slice(0, Math.round(o.n)); } });
  gsap.fromTo(".leaf .ok li", { opacity: 0, x: ar() ? 10 : -10 }, { opacity: 1, x: 0, stagger: 0.12, delay: 1.4, duration: 0.4, overwrite: true });
}

/* SCR-03: a password can be shown while it is typed. */
function passwordField(label, autocomplete) {
  return `<div class="field"><label for="pw">${esc(t(label))}</label><div class="pw"><input id="pw" type="password" autocomplete="${autocomplete}" required>
    <button type="button" class="btn quiet" data-show-pw aria-controls="pw" aria-pressed="false">${esc(t("showPw"))}</button></div></div>`;
}
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-show-pw]");
  if (!b) return;
  const input = document.getElementById("pw"), show = input.type === "password";
  input.type = show ? "text" : "password";
  b.setAttribute("aria-pressed", String(show));
  b.textContent = t(show ? "hidePw" : "showPw");
});

function signupForm() {
  return `<form id="f" class="panel join-form" novalidate>
    <h3 class="form-title">${esc(t("signupTitle"))}</h3>
    <div class="field"><label for="email">${esc(t("email"))}</label><input id="email" type="email" autocomplete="email" required aria-describedby="email-use">
      <p class="hint" id="email-use">${esc(t("emailUse"))}</p><p class="hint" id="email-slip" role="status"></p></div>
    ${passwordField("password", "new-password")}
    <label class="check"><input type="checkbox" id="adult"> <span>${esc(t("adult"))}</span></label>
    <div class="consent"><p>${esc(t("consentText"))}</p><label class="check"><input type="checkbox" id="consent"> <span>${esc(t("consent"))}</span></label></div>
    <div class="consent"><p>${esc(t("disclaimerText"))}</p><label class="check"><input type="checkbox" id="disc"> <span>${esc(t("disclaimer"))}</span></label></div>
    <p class="error" id="err" role="alert"></p>
    <button class="btn block lg" type="submit" id="submit">${esc(t("create"))}</button>
    <p class="form-links"><button class="btn quiet" type="button" id="to-login">${esc(t("haveAccount"))}</button></p>
    ${langSwitch()}
  </form>`;
}

/* A mistyped address belongs to someone else, who would then receive the codes of this account. The usual slips (one
   letter missing, added, changed or swapped in a well-known domain) are pointed out; the person decides. */
const MAIL_DOMAINS = ["gmail.com", "yahoo.com", "yahoo.fr", "hotmail.com", "hotmail.fr", "outlook.com", "outlook.fr", "live.com", "live.fr", "icloud.com", "topnet.tn", "gnet.tn", "planet.tn"];
function oneSlipApart(a, b) {
  let i = 0;
  while (i < Math.min(a.length, b.length) && a[i] === b[i]) i++;
  const rest = (n, m) => a.slice(i + n) === b.slice(i + m);
  return a !== b && (rest(1, 0) || rest(0, 1) || rest(1, 1) || (a[i] === b[i + 1] && a[i + 1] === b[i] && rest(2, 2)));
}
function likelyEmail(typed) {
  const [name, domain = ""] = typed.trim().toLowerCase().split("@");
  const near = name && !MAIL_DOMAINS.includes(domain) && MAIL_DOMAINS.find((d) => oneSlipApart(domain, d));
  return near ? `${name}@${near}` : "";
}
function pointOutSlip(input, box) {
  const likely = likelyEmail(input.value);
  box.innerHTML = likely ? `${esc(t("meant"))} <button type="button" class="btn quiet inline"><bdi>${esc(likely)}</bdi></button>` : "";
  if (likely) box.querySelector("button").onclick = () => { input.value = likely; box.textContent = ""; input.focus(); };
}

function signup(toForm) {
  landing(signupForm(), () => {
    const email = document.getElementById("email");
    email.addEventListener("change", () => pointOutSlip(email, document.getElementById("email-slip")));
    document.getElementById("to-login").onclick = () => login(true);
    document.getElementById("f").onsubmit = (e) => {
      e.preventDefault();
      const err = document.getElementById("err");
      if (!document.getElementById("disc").checked) { err.textContent = t("needDisc"); document.getElementById("disc").focus(); return; }
      busy(document.getElementById("submit"), async () => {
        try {
          const out = await api("POST", "/auth/register", {
            email: document.getElementById("email").value, password: document.getElementById("pw").value, language: S.lang,
            isAdultConfirmed: document.getElementById("adult").checked,
            consent: { granted: document.getElementById("consent").checked, textVersion: "c-1" }, disclaimerVersion: "d-1",
          });
          keepTokens(out);
          await loadMe();
          disclaimerGate(() => profileEditor(null, "SELF"));
        } catch (ex) { showAccountError(err, ex); }
      });
    };
  }, false, toForm);
}

/* The problem next to its field. A password that is long enough but too easy has its own message (E-VAL-004). */
function showAccountError(box, ex) {
  const HELP = { email: "emailHelp", password: "passwordHelp", newPassword: "passwordHelp", code: "codeHelp" };
  const shown = showFieldErrors(ex.fields || [], (f) => (ex.code === "E-VAL-004" ? ex.message : t(HELP[f] || "genericError")));
  if (shown && ex.code === "E-VAL-004") box.textContent = "";
  else showError(box, ex);
}

function login(toForm) {
  landing(`<form id="f" class="panel join-form">
    <h3 class="form-title">${esc(t("loginTitle"))}</h3>
    <div class="field"><label for="email">${esc(t("email"))}</label><input id="email" type="email" autocomplete="email" required></div>
    ${passwordField("passwordShort", "current-password")}
    <p class="error" id="err" role="alert"></p>
    <button class="btn block lg" type="submit" id="submit">${esc(t("login"))}</button>
    <p class="form-links"><button class="btn quiet" type="button" id="to-reset">${esc(t("forgotPw"))}</button>
      <button class="btn quiet" type="button" id="to-signup">${esc(t("noAccount"))}</button></p>
    ${langSwitch()}
  </form>`, () => {
    document.getElementById("to-signup").onclick = () => signup(true);
    document.getElementById("to-reset").onclick = () => reset(document.getElementById("email").value.trim());
    document.getElementById("f").onsubmit = (e) => {
      e.preventDefault();
      busy(document.getElementById("submit"), async () => {
        try {
          const out = await api("POST", "/auth/login", { email: document.getElementById("email").value, password: document.getElementById("pw").value });
          keepTokens(out);
          await loadMe();
          disclaimerGate(home);
        } catch (ex) { showError("#err", ex); }
      });
    };
  }, true, toForm);
}

/* SCR-03 "Forgot password" (API-04, API-31): the email, then the code of the message with the new password. Also opened
   from the settings, to change the password. The email stays in memory only: not in the address, not in the storage. */
function reset(email = "", sent = null) {
  S.route = "reset"; setPath("/reset"); hideDanger();
  if (S.token) mainNav(); else nav([]);
  render(`<form id="f" class="panel join-form" novalidate>
    <h1 class="form-title">${esc(t("resetTitle"))}</h1>
    ${sent ? `<p class="address"><bdi>${esc(email)}</bdi></p><p role="status">${esc(t("codeSent", { n: sent.codeValidMinutes }))}</p>
      ${sent.delivery === "OUTBOX" ? `<div class="consent"><p>${esc(t("codeOutbox"))}</p></div>` : ""}
      <input type="hidden" id="email" autocomplete="username" value="${esc(email)}">
      <div class="field"><label for="code">${esc(t("code"))}</label>
        <input id="code" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="20" dir="ltr" required aria-describedby="code-help"><p class="hint" id="code-help">${esc(t("codeHelp"))}</p></div>
      ${passwordField("newPw", "new-password")}`
    : `<p class="muted">${esc(t("resetLead"))}</p>
      <div class="field"><label for="email">${esc(t("email"))}</label><input id="email" type="email" autocomplete="email" required value="${esc(email)}"></div>`}
    <p class="error" id="err" role="alert"></p>
    <button class="btn block lg" type="submit" id="submit">${esc(t(sent ? "changePw" : "sendCode"))}</button>
    <p class="form-links">${sent ? `<button class="btn quiet" type="button" id="again">${esc(t("resendCode"))}</button>` : ""}
      ${S.token ? "" : `<button class="btn quiet" type="button" id="to-login">${esc(t("backToLogin"))}</button>`}</p>
    ${langSwitch()}
  </form>`);
  bindLang(() => reset(document.getElementById("email").value.trim(), sent));
  const err = document.getElementById("err");
  const ask = (address, btn) => busy(btn, async () => {
    try { reset(address, await api("POST", "/auth/password-reset-requests", { email: address })); } catch (ex) { showAccountError(err, ex); }
  });
  if (document.getElementById("to-login")) document.getElementById("to-login").onclick = () => login(true);
  if (sent) document.getElementById("again").onclick = (e) => ask(email, e.currentTarget);
  document.getElementById("f").onsubmit = (e) => {
    e.preventDefault();
    const submit = document.getElementById("submit");
    if (!sent) return ask(document.getElementById("email").value.trim(), submit);
    busy(submit, async () => {
      try {
        await api("POST", "/auth/password-resets", { email, code: document.getElementById("code").value, newPassword: document.getElementById("pw").value });
        endSession();
        passwordChanged(email);
      } catch (ex) { showAccountError(err, ex); }
    });
  };
  if (sent) document.getElementById("code").focus({ preventScroll: true });
}

function passwordChanged(email) {
  S.route = "reset"; setPath("/login", { replace: true }); nav([]);
  render(`<div class="panel join-form" role="status"><input type="hidden" id="email" value="${esc(email)}">
    <h1 class="form-title">${esc(t("pwChangedTitle"))}</h1><p>${esc(t("pwChanged"))}</p>
    <button class="btn block lg" type="button" id="to-login">${esc(t("login"))}</button></div>`);
  document.getElementById("to-login").onclick = () => login(true);
}

async function loadMe() {
  S.me = await api("GET", "/me");
  setLang(S.me.language);
  const health = await fetch("/api/v1/health").then((r) => r.json());
  S.dataStatus = health.dataStatus;
  document.getElementById("draft-banner").hidden = health.dataStatus === "VALIDATED";
}

/* FR-05 / AC-04: when the disclaimer has a new version, it is shown and acknowledged (API-08) before anything else.
   `next` is the screen the user was going to. */
function disclaimerGate(next) {
  if (S.me.disclaimerVersionAcknowledged === S.me.currentDisclaimerVersion) return next();
  S.route = "disclaimer"; nav([[t("logout"), "logout", "out"]]); hideDanger();
  render(`<div class="panel join-form"><p class="lead">${esc(t("disclaimerText"))}</p>
    <p class="error" id="err" role="alert"></p>
    <button class="btn block lg" type="button" id="ack">${esc(t("disclaimer"))}</button></div>`);
  const btn = document.getElementById("ack");
  btn.onclick = () => busy(btn, async () => {
    try {
      await api("POST", "/me/disclaimer-ack", { version: S.me.currentDisclaimerVersion });
    } catch (ex) { showError("#err", ex); return; }
    S.me.disclaimerVersionAcknowledged = S.me.currentDisclaimerVersion;
    next();
  });
}

function mainNav() { nav([[t("home"), "home", "home"], [t("settings"), "settings", "gear"], [t("logout"), "logout", "out"]]); }

// ------------------------------------------------------------------ SCR-04 home
/* A number with its word. Arabic has one, two, 3–10 and 11 or more, and says one and two without the digit. */
const COUNTED = {
  fr: { years: ["an", "ans"], months: ["mois", "mois"], times: ["fois", "fois"] },
  ar: { years: ["سنة واحدة", "سنتان", "سنوات", "سنة"], months: ["شهر واحد", "شهران", "أشهر", "شهرًا"], times: ["مرة واحدة", "مرتين", "مرات", "مرة"] },
};
function counted(n, unit) {
  const forms = COUNTED[S.lang][unit];
  if (S.lang === "fr") return `${n} ${forms[n > 1 ? 1 : 0]}`;
  return n === 1 || n === 2 ? forms[n - 1] : `${n} ${forms[n >= 3 && n <= 10 ? 2 : 3]}`;
}
/* Months count for a child under 6: at 2 the app starts to give advice, and doses change with the age. */
function ageText(months) {
  const years = Math.floor(months / 12), rest = months % 12;
  if (years < 2) return counted(months, "months");
  return counted(years, "years") + (years < 6 && rest ? ` ${t("and")}${S.lang === "ar" ? "" : " "}${counted(rest, "months")}` : "");
}

async function home() {
  S.route = "home"; setPath("/"); mainNav(); hideDanger(); S.seenDanger = [];
  let data;
  try { data = await read("/profiles"); } catch (ex) { if (unreachable(ex)) return notOpened(ex); render(`<p class="error">${esc(ex.message)}</p>`); return; }
  const expired = data.items.flatMap((p) => p.expiredConsultations.map((e) =>
    `<div class="note info">${icon("clock")}<span>${esc(t("expired").replace("{d}", fmtDate(e.startedAt)))}</span></div>`));
  const consentBox = S.me && !S.me.consentActive
    ? `<div class="note info">${icon("info")}<div>${esc(t("consentMissing"))}<p class="error" id="consent-err" role="alert"></p><div class="actions" style="margin-top:8px"><button class="btn" id="consent">${esc(t("giveConsent"))}</button></div></div></div>` : "";
  const cards = data.items.map((p) => `<article class="person">
      <div class="avatar" aria-hidden="true">${esc((p.fullName || "?").trim().charAt(0).toUpperCase())}</div>
      <h2 data-flip-id="person-${p.profileId}">${esc(p.fullName)}</h2>
      <div class="meta">${esc(t(p.relation === "SELF" ? "you" : "child"))} · ${esc(ageText(p.ageMonths))}${p.eligible ? "" : ` · ${esc(t("under2"))}`}</div>
      ${p.unfinishedConsultation ? `<p class="hint">${icon("clock")} ${esc(t("resumeHint"))}</p>` : ""}
      <div class="actions"><button class="btn" data-start="${p.profileId}">${esc(t(p.unfinishedConsultation ? "resume" : "feelSick"))}</button>
      <button class="btn secondary" data-history="${p.profileId}">${esc(t("history"))}</button>
      <button class="btn quiet" data-edit="${p.profileId}">${esc(t("edit"))}</button></div></article>`).join("");
  const hasSelf = data.items.some((p) => p.relation === "SELF");
  render(`${expired.join("")}${consentBox}<h1>${esc(t("homeTitle"))}</h1><p class="lead">${esc(t("homeLead"))}</p>
    <div class="people">${cards}</div>
    <div class="add-row">${hasSelf ? "" : `<button class="btn secondary" id="add-self">${esc(t("addSelf"))}</button>`}
    <button class="btn secondary" id="add-child">${esc(t("addChild"))}</button></div>`);
  const byId = Object.fromEntries(data.items.map((p) => [p.profileId, p]));
  document.querySelectorAll("[data-start]").forEach((b) => b.onclick = () => beforeWeStart(byId[b.dataset.start]));
  document.querySelectorAll("[data-history]").forEach((b) => b.onclick = () => { flipFrom(b.closest(".person").querySelector("[data-flip-id]")); historyList(byId[b.dataset.history]); });
  document.querySelectorAll("[data-edit]").forEach((b) => b.onclick = () => profileEditor(b.dataset.edit));
  const addSelf = document.getElementById("add-self"); if (addSelf) addSelf.onclick = () => profileEditor(null, "SELF");
  document.getElementById("add-child").onclick = () => profileEditor(null, "CHILD");
  bindConsent(() => disclaimerGate(home));
}

/* FR-04: the consent, when the account does not have it (home and settings). */
function bindConsent(then) {
  const btn = document.getElementById("consent");
  if (btn) btn.onclick = () => busy(btn, async () => {
    try { await api("POST", "/me/consent", { textVersion: "c-1", granted: true }); await loadMe(); } catch (ex) { return showError("#consent-err", ex); }
    then();
  });
}

// ------------------------------------------------------------------ SCR-05 profile editor
const LISTS = [["allergies", "ALLERGY"], ["conditions", "CONDITION"], ["medications", "MEDICATION"]];

/* One list of the profile: the common items as chips, and a field that finds all the others by name, brand or
   abbreviation (API-10). A text that is not recognised can be kept: its chip stays, and the note says what it means. */
function termPicker(field, kind, saved, quick) {
  const el = (part) => document.getElementById(field + part);
  const input = el("Other"), found = el("Found"), chips = el("Chips"), none = document.querySelector(`input[name=${field}None]`);
  const boxes = () => [...chips.querySelectorAll("input")];
  let asked = 0, timer = 0, active = -1;

  const notes = () => {
    el("Notes").innerHTML = boxes().filter((c) => c.checked && ("free" in c.dataset || "unchecked" in c.dataset))
      .map((c) => `<p class="hint">${icon("info")} <span><b>${esc(c.dataset.label)}</b> ${esc(t("free" in c.dataset ? "notKnown" : "notChecked"))}</span></p>`).join("");
  };
  const chip = (x, checked, first) => {
    const same = boxes().find((c) => c.value === (x.code || x.freeText) && ("free" in c.dataset) === !x.code);
    if (same) { same.checked = same.checked || checked; return; }
    const label = x.label || x.freeText;
    chips.insertAdjacentHTML(first ? "afterbegin" : "beforeend", `<label class="chip${x.code ? "" : " unknown"}"><input type="checkbox" name="${field}" value="${esc(x.code || x.freeText)}" data-label="${esc(label)}" ${x.code ? "" : "data-free"} ${x.checked === false ? "data-unchecked" : ""} ${checked ? "checked" : ""}> <span>${esc(label)}</span></label>`);
  };
  const close = () => { asked++; clearTimeout(timer); found.hidden = true; found.innerHTML = ""; active = -1; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); };
  const add = (list) => {
    list.forEach((x) => chip(x, true, true));
    none.checked = false; input.value = ""; close(); notes(); input.focus();
  };
  const show = (list, title, typed) => {
    const options = [...list.slice(0, 8), ...(typed ? [{ freeText: typed }] : [])];
    if (!options.length) return close();
    found.innerHTML = (title ? `<p class="found-title">${esc(title)}</p>` : "") + options.map((x, i) =>
      `<div class="option" role="option" id="${field}Opt${i}" aria-selected="false">${x.code ? esc(x.label) + (x.match ? ` <small>${esc(x.match)}</small>` : "") : `${esc(t("keepText"))} « ${esc(x.freeText)} »`}</div>`).join("");
    found.hidden = false; active = -1; input.setAttribute("aria-expanded", "true");
    found.querySelectorAll(".option").forEach((o, i) => { o.onmousedown = (e) => e.preventDefault(); o.onclick = () => add([options[i]]); });
  };
  const ask = async (text) => {   // null when a newer question was asked meanwhile
    const mine = ++asked;
    const out = await api("POST", "/reference/terms/search", { kind, q: text });
    return mine === asked && input.isConnected ? out : null;
  };
  const addTyped = async () => {   // false when the user still has to choose
    const text = input.value.trim();
    if (!text) { input.focus(); return true; }
    clearTimeout(timer);
    let out;
    try { out = await ask(text); } catch (e) { add([{ freeText: text }]); return true; }   // no network: the server recognises it when the profile is saved
    if (!out) return false;
    const near = out.items.length ? out.items : out.close;
    if (!out.recognised.length && near.length) { show(near, t("meant"), text); return false; }
    add(out.recognised.length ? out.recognised : [{ freeText: text }]);
    return true;
  };
  const move = (step) => {
    const options = [...found.querySelectorAll(".option")];
    if (!options.length) return;
    active = (active + step + options.length) % options.length;
    options.forEach((o, i) => o.setAttribute("aria-selected", String(i === active)));
    options[active].scrollIntoView({ block: "nearest" });
    input.setAttribute("aria-activedescendant", options[active].id);
  };
  input.addEventListener("input", () => {
    const text = input.value.trim();
    if (text) none.checked = false;
    clearTimeout(timer);
    if (text.length < 2) return close();
    timer = setTimeout(async () => {
      try { const out = await ask(text); if (out) show(out.items.length ? out.items : out.close, out.items.length ? "" : out.close.length ? t("meant") : ""); }
      catch (e) { /* the text can still be added and saved */ }
    }, 250);
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); move(e.key === "ArrowDown" ? 1 : active < 0 ? 0 : -1); }
    else if (e.key === "Escape" && !found.hidden) { e.stopPropagation(); close(); }
    else if (e.key === "Enter") { e.preventDefault(); if (active >= 0) found.querySelectorAll(".option")[active].click(); else addTyped(); }
  });
  el("Add").onclick = addTyped;
  none.addEventListener("change", () => { if (none.checked) { boxes().forEach((c) => { c.checked = false; }); input.value = ""; close(); notes(); } });
  chips.addEventListener("change", (e) => { if (e.target.checked) none.checked = false; notes(); });
  saved.forEach((i) => { if (i.freeText || i.label) chip({ code: i.termCode, label: i.label, checked: i.checked, freeText: i.freeText }, true); });
  quick.forEach((x) => chip(x, false));
  notes();
  input.closest(".field").addEventListener("focusout", (e) => { if (!e.currentTarget.contains(e.relatedTarget)) close(); });
  return { field, commit: async () => { if (!input.value.trim() || await addTyped()) return true; input.focus(); return false; } };
}

/* `missing`: fields the profile still has to answer before a consultation (API-12 missingAnswers). */
async function profileEditor(profileId, relation, missing = []) {
  S.route = "profile"; setPath(profileId ? "/profile/" + profileId : "/profile/new/" + relation); mainNav();
  let p = { relation, sex: "", smokingStatus: "NEVER", alcoholUse: "NONE", allergies: [], conditions: [], medications: [] };
  const quick = {};
  try {
    if (profileId) p = await read("/profiles/" + profileId);
    for (const [field, kind] of LISTS) quick[field] = (await read("/reference/terms?kind=" + kind)).items.filter((x) => x.quick);
  } catch (ex) { return notOpened(ex); }
  relation = p.relation;
  const opt = (values, current) => values.map((v) => `<option value="${v}" ${current === v ? "selected" : ""}>${esc(t(v))}</option>`).join("");
  const triOpt = (current) => ["NO", "YES", "NOT_SURE"].map((v) => `<option value="${v}" ${current === v ? "selected" : ""}>${esc(t(v === "NOT_SURE" ? "notSure" : v.toLowerCase()))}</option>`).join("");
  const listHtml = ([field]) => `<fieldset class="panel picker"><legend>${esc(t(field))}</legend>
      <label class="check"><input type="checkbox" name="${field}None" ${p[field + "None"] ? "checked" : ""}> <span>${esc(t("none"))}</span></label>
      <div class="field"><label for="${field}Other">${esc(t("find")[field])}</label>
      <div class="find"><input type="text" id="${field}Other" maxlength="100" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="done" role="combobox" aria-expanded="false" aria-autocomplete="list" aria-controls="${field}Found" aria-describedby="${field}Hint">
      <button type="button" class="btn secondary" id="${field}Add">${esc(t("add"))}</button></div>
      <p class="hint" id="${field}Hint">${esc(t("otherHint"))}</p>
      <div class="found" id="${field}Found" role="listbox" aria-label="${esc(t(field))}" hidden></div></div>
      <div class="chips" id="${field}Chips"></div><div class="picker-notes" id="${field}Notes" role="status"></div></fieldset>`;
  render(`<h1>${esc(t(relation === "CHILD" ? "childProfileTitle" : "profileTitle"))}</h1>
  ${missing.length ? `<div class="note info">${icon("info")}<span>${esc(t("completeProfile"))} ${esc(missing.map((f) => t(FIELD_LABEL[f])).join(S.lang === "ar" ? "، " : ", "))}</span></div>` : ""}
  <form id="f" novalidate>
    <div class="panel">
      <div class="field" style="margin-top:0"><label for="fullName">${esc(t("fullName"))}</label><input id="fullName" type="text" autocomplete="name" value="${esc(p.fullName)}" required></div>
      <div class="row2">
        <div class="field"><label for="dob">${esc(t("dob"))}</label><input id="dob" type="date" value="${esc(p.dateOfBirth)}" aria-describedby="age" required><p class="hint" id="age" role="status"></p></div>
        <div class="field"><label for="sex">${esc(t("sex"))}</label><select id="sex"><option value=""></option>
          <option value="F" ${p.sex === "F" ? "selected" : ""}>${esc(t("female"))}</option><option value="M" ${p.sex === "M" ? "selected" : ""}>${esc(t("male"))}</option></select></div>
      </div>
      <div class="row2">
        <div class="field"><label for="weight">${esc(t("weight"))}</label><input id="weight" ${NUMBER_FIELD} inputmode="decimal" value="${esc(withComma(p.weightKg))}" required></div>
        <div class="field"><label for="height">${esc(t("height"))}</label><input id="height" ${NUMBER_FIELD} inputmode="decimal" value="${esc(withComma(p.heightCm))}"></div>
      </div>
      <div id="sure" class="field" hidden><span class="label" id="sure-l">${esc(t("sureWeight"))}</span>
        <div class="seg" role="radiogroup" aria-labelledby="sure-l"><label><input type="radio" name="sure" value="yes" ${p.weightUncertain ? "" : "checked"}> ${esc(t("yes"))}</label>
        <label><input type="radio" name="sure" value="no" ${p.weightUncertain ? "checked" : ""}> ${esc(t("no"))}</label></div>
        <p class="hint">${esc(t("sureWeightHelp"))}</p></div>
      <div class="row2">
        <div class="field"><label for="smoking">${esc(t("smoking"))}</label><select id="smoking">${opt(["NEVER", "FORMER", "CURRENT"], p.smokingStatus)}</select></div>
        <div class="field"><label for="alcohol">${esc(t("alcohol"))}</label><select id="alcohol">${opt(["NONE", "OCCASIONAL", "REGULAR"], p.alcoholUse)}</select></div>
      </div>
      <div id="preg" class="row2" hidden>
        <div class="field"><label for="pregnancy">${esc(t("pregnancy"))}</label><select id="pregnancy"><option value=""></option>${triOpt(p.pregnancyStatus)}</select></div>
        <div class="field"><label for="breastfeeding">${esc(t("breastfeeding"))}</label><select id="breastfeeding"><option value=""></option>${triOpt(p.breastfeedingStatus)}</select></div>
      </div>
    </div>
    ${LISTS.map(listHtml).join("")}
    <p class="error" id="err" role="alert"></p>
    <div class="actions"><button class="btn lg" type="submit" id="submit">${esc(t("save"))}</button><button class="btn quiet" type="button" id="cancel">${esc(t("cancel"))}</button></div>
  </form>
  ${profileId ? `<div class="panel" id="delete-box" style="margin-top:var(--s5)"><button class="btn quiet" type="button" id="delete">${esc(t("deleteProfile"))}</button>
    <div id="delete-sure" hidden><p>${esc(t("deleteProfileHelp", { name: p.fullName }))}</p><p class="error" id="delete-err" role="alert"></p>
    <div class="actions"><button class="btn danger" type="button" id="delete-yes">${esc(t("deleteForGood"))}</button><button class="btn quiet" type="button" id="delete-no">${esc(t("cancel"))}</button></div></div></div>` : ""}`);
  const ageMonths = () => {   // whole months, as the server counts them; -1 without a date
    const d = new Date(document.getElementById("dob").value + "T00:00"), now = new Date();
    if (isNaN(d)) return -1;
    return (now.getFullYear() - d.getFullYear()) * 12 + now.getMonth() - d.getMonth() - (now.getDate() < d.getDate() ? 1 : 0);
  };
  const refresh = () => {
    const months = ageMonths(), a = Math.floor(months / 12);   // 55 years and 6 months is 55 (FR-12)
    // The age in words shows a wrong year at once: it decides between advice, a child's dose and a doctor (FR-14)
    document.getElementById("age").textContent = months < 0 || a > 120 ? "" : `${t("ageLabel")} ${ageText(months)}${relation === "CHILD" && months < 24 ? ` — ${t("under2")}` : ""}`;
    document.getElementById("preg").hidden = !(document.getElementById("sex").value === "F" && a >= 12 && a <= 55);
    document.getElementById("sure").hidden = !(relation === "CHILD" && document.getElementById("weight").value);
  };
  ["dob", "sex", "weight"].forEach((id) => document.getElementById(id).addEventListener("input", refresh));
  refresh();
  const pickers = LISTS.map(([field, kind]) => termPicker(field, kind, p[field] || [], quick[field]));
  document.getElementById("cancel").onclick = home;
  if (profileId) {   // API-15: asked twice, because the consultations go with it
    const ask = document.getElementById("delete"), sure = document.getElementById("delete-sure"), yes = document.getElementById("delete-yes");
    ask.onclick = () => { ask.hidden = true; sure.hidden = false; document.getElementById("delete-no").focus(); };
    document.getElementById("delete-no").onclick = () => { sure.hidden = true; ask.hidden = false; ask.focus(); };
    yes.onclick = () => busy(yes, async () => { try { await api("DELETE", "/profiles/" + profileId); home(); } catch (ex) { showError("#delete-err", ex); } });
  }
  document.getElementById("f").onsubmit = async (e) => {
    e.preventDefault();
    for (const picker of pickers) {   // a name typed but not added yet
      if (await picker.commit()) continue;
      document.getElementById("err").textContent = `${t("chooseOne")} (${t(picker.field)})`;
      return;
    }
    const val = (id) => document.getElementById(id).value;
    const body = {
      relation, fullName: val("fullName").trim(), dateOfBirth: val("dob"), sex: val("sex"),
      weightKg: typedNumber("weight"),
      weightUncertain: relation === "CHILD" && document.querySelector("input[name=sure]:checked")?.value === "no",
      heightCm: typedNumber("height"),
      smokingStatus: val("smoking"), alcoholUse: val("alcohol"),
    };
    if (!document.getElementById("preg").hidden) { body.pregnancyStatus = val("pregnancy") || null; body.breastfeedingStatus = val("breastfeeding") || null; }
    for (const [field] of LISTS) {
      const items = [...document.querySelectorAll(`input[name=${field}]:checked`)].map((c) => ("free" in c.dataset ? { freeText: c.value } : { termCode: c.value }));
      body[field] = items;
      body[field + "None"] = document.querySelector(`input[name=${field}None]`).checked && items.length === 0;
    }
    if (profileId) body.version = p.version;
    const blank = LISTS.map(([f]) => f).filter((f) => !body[f].length && !body[f + "None"]);
    if (blank.length) {   // the server refuses it too; this says what to do, for every list at once
      document.getElementById("err").textContent = `${t("listNeeded")} ${blank.map((f) => t(f)).join(S.lang === "ar" ? "، " : ", ")}`;
      return;
    }
    busy(document.getElementById("submit"), async () => {
      try {
        if (profileId) await api("PUT", "/profiles/" + profileId, body); else await api("POST", "/profiles", body);
        home();
      } catch (ex) {
        showError("#err", ex);
        const adult = relation === "SELF" || Math.floor(ageMonths() / 12) >= 18;
        const help = { fullName: "nameHelp", dateOfBirth: relation === "SELF" ? "dobSelfHelp" : "dobChildHelp", weightKg: adult ? "weightAdultHelp" : "weightChildHelp",
          heightCm: adult ? "heightAdultHelp" : "heightChildHelp" };
        showFieldErrors(ex.fields || [], (f) => t(help[f] || "chooseHelp"));
      }
    });
  };
}

// ------------------------------------------------------------------ SCR-15 before we start
async function beforeWeStart(p) {
  if (p.missingAnswers.length) return profileEditor(p.profileId, null, p.missingAnswers);
  S.route = "consult"; setPath("/start/" + p.profileId); mainNav();
  const stepOpts = { kind: "step" };
  const extra = {};
  const steps = [];
  if (p.needsPregnancyCheck) steps.push("pregnancy");
  if (p.isChild && p.eligible) steps.push("weight");
  if (p.eligible) steps.push("meds");
  const go = async () => {
    try {
      const out = await api("POST", "/consultations", { profileId: p.profileId, ...extra });
      S.seenDanger = (out.step.dangerNotice && out.step.dangerNotice.signCodes) || [];
      S.child = p.isChild ? { cid: out.consultationId, name: p.fullName } : null;
      if (out.step.type === "RESULT") return resultScreen(out.consultationId);
      if (out.step.canDescribe) return describe(out.consultationId, out.step);
      next(out.consultationId, out.step);   // the unfinished consultation, where it was left (FR-13)
    } catch (ex) {
      if ((ex.fields || []).includes("weightKg")) {   // asked again, with what is accepted
        problem = accepted; steps.unshift("weight");
        return nextCheck();
      }
      render(`<p class="error" role="alert">${esc(ex.message)}</p><div class="actions"><button class="btn" id="again">${esc(t("retry"))}</button><button class="btn quiet" id="leave">${esc(t("back"))}</button></div>`);
      const again = document.getElementById("again");
      again.onclick = () => busy(again, go); document.getElementById("leave").onclick = home;
    }
  };
  let problem = "";
  const accepted = t(p.ageYears >= 18 ? "weightAdultHelp" : "weightChildHelp");
  const head = `<span class="tag">${esc(t("beforeTitle"))} · ${esc(p.fullName)}</span>`;
  const nextCheck = () => {
    const step = steps.shift();
    if (!step) return go();
    if (step === "pregnancy") {
      render(`${head}<h1 class="question">${esc(t("pregnantNow"))}</h1>
        <div class="answers">${["NO", "YES", "NOT_SURE"].map((v) => `<button class="answer" data-v="${v}"><span class="dot"></span>${esc(t(v === "NOT_SURE" ? "notSure" : v.toLowerCase()))}</button>`).join("")}</div>`, stepOpts);
      document.querySelectorAll("[data-v]").forEach((b) => b.onclick = () => { extra.pregnancyReconfirmed = b.dataset.v; nextCheck(); });
    } else if (step === "weight") {
      render(`${head}<h1 class="question"><label for="w">${esc(t("childWeightNow"))}</label></h1>
        <div class="number-entry"><input id="w" ${NUMBER_FIELD} inputmode="decimal"><span class="muted">${esc(t("kg"))}</span></div>${problem ? `<p class="error" role="alert">${esc(problem)}</p>` : ""}
        <p class="question" style="font-size:1.25rem;margin-top:var(--s6)">${esc(t("sureWeight"))}</p><p class="hint">${esc(t("sureWeightHelp"))}</p>
        <div class="answers"><button class="answer" data-sure="yes"><span class="dot"></span>${esc(t("yes"))}</button><button class="answer" data-sure="no"><span class="dot"></span>${esc(t("no"))}</button></div>`, stepOpts);
      document.querySelectorAll("[data-sure]").forEach((b) => b.onclick = () => {
        const w = typedNumber("w");
        if (typeof w === "string") { problem = accepted; steps.unshift("weight"); return nextCheck(); }
        if (w !== null) extra.weightKg = w;
        problem = "";
        extra.weightUncertain = b.dataset.sure === "no";
        nextCheck();
      });
    } else {
      render(`${head}<h1 class="question">${esc(t("newMeds"))}</h1>
        <div class="answers"><button class="answer" id="no"><span class="dot"></span>${esc(t("no"))}</button><button class="answer" id="yes"><span class="dot"></span>${esc(t("yes"))} — ${esc(t("updateProfile"))}</button></div>`, stepOpts);
      document.getElementById("no").onclick = nextCheck;
      document.getElementById("yes").onclick = () => profileEditor(p.profileId);
    }
  };
  nextCheck();
}

/* The screen can be behind the server: a reply was lost, another tab moved on, or the consultation expired. After such
   an error the consultation is read again and shown where it really is. */
async function catchUp(cid, ex, stillHere) {
  showError("#err", ex);   // at once: reading the consultation can take seconds on a bad network
  if (["E-NET-001", "E-SYS-001", "E-DATA-002"].includes(ex.code)) {   // nobody checked the answer: it may be "I cannot breathe" (NFR-17)
    document.getElementById("err").insertAdjacentHTML("beforeend",
      `<span class="urgent-help">${esc(t("urgentHelp"))} <span><a href="tel:190" class="num">190</a> <a href="tel:198" class="num">198</a></span></span>`);
  }
  if (!["E-NET-001", "E-CONS-005", "E-CONS-006", "E-VAL-001"].includes(ex.code)) return;   // E-VAL-001: no longer this question
  try {
    const s = await read("/consultations/" + cid);
    if (s.status === "ABANDONED") return home();   // it says that the consultation expired (RV-32)
    if (s.status !== "IN_PROGRESS") return resultScreen(cid);
    if (!stillHere(s.step)) next(cid, s.step);
  } catch (e) { /* still no network: the message above stays */ }
}

// ------------------------------------------------------------------ SCR-13 describe
function consultPath(cid) { setPath("/consult/" + cid, { replace: /^\/(consult|start)\//.test(currentPath()) }); }

/* The questions say "vous": for a child, each screen names the child the answers are about. */
const forChild = (cid) => (S.child && S.child.cid === cid ? `<p class="kicker for-child">${esc(t("answerFor"))} <b>${esc(S.child.name)}</b></p>` : "");

function describe(cid, firstStep) {
  consultPath(cid);
  render(`${forChild(cid)}<span class="tag">${esc(t("describeShort"))}</span><h1 id="describe-title" style="margin-top:var(--s4)">${esc(t("describeTitle"))}</h1>
    <p class="lead">${esc(t("describeHelp"))}</p>
    <div class="describe-box">
    <textarea id="txt" aria-labelledby="describe-title" maxlength="1000" autocomplete="off" spellcheck="false" aria-describedby="hint"></textarea></div>
    <p class="hint" id="hint">${icon("info")} ${esc(t("describeHint"))}</p><p class="error" id="err" role="alert"></p>
    <div class="actions"><button class="btn lg" id="send">${esc(t("send"))}</button><button class="btn secondary lg" id="skip">${esc(t("skip"))}</button></div>`, { kind: "step" });
  document.getElementById("skip").onclick = () => question(cid, firstStep);
  const send = document.getElementById("send");
  send.onclick = () => {
    const text = document.getElementById("txt").value.trim();
    if (!text) { document.getElementById("txt").focus(); return; }
    busy(send, async () => {
      try {
        const out = await api("POST", `/consultations/${cid}/description`, { text });
        if (out.pendingStep === "DANGER_CONFIRMATION") return question(cid, out.step);
        if (out.pendingStep === "CONVERTED_CONFIRMATION") return confirmConverted(cid, out.step);
        if (out.step.type === "RESULT") return next(cid, out.step);   // a part of the service failed: its guidance
        render(`<div class="note blue">${icon("info")}<span>${esc(t("fallback"))}</span></div>`);
        setTimeout(() => question(cid, out.step), 900);
      } catch (ex) { await catchUp(cid, ex, (step) => step.canDescribe); }
    });
  };
}

// ------------------------------------------------------------------ SCR-14 confirm converted
async function confirmConverted(cid, step) {
  consultPath(cid);
  await showDanger(step.dangerNotice);
  render(`<span class="tag">${esc(t("describeShort"))}</span><h1 style="margin-top:var(--s4)">${esc(t("confirmTitle"))}</h1><p class="lead">${esc(t("confirmHelp"))}</p>
    <div class="panel"><ul class="converted">${step.converted.map((c) => `<li><label class="check"><input type="checkbox" checked value="${esc(c.questionCode)}"> <span>${esc(c.label)}</span></label></li>`).join("")}</ul></div>
    <p class="error" id="err"></p><button class="btn block lg" id="ok">${esc(t("confirm"))}</button>`, { kind: "step" });
  const ok = document.getElementById("ok");
  const keyOf = keyring();
  ok.onclick = () => busy(ok, async () => {
    const items = [...document.querySelectorAll(".converted input[type=checkbox]")].map((c) => ({ questionCode: c.value, confirmed: c.checked }));
    try {
      const out = await api("POST", `/consultations/${cid}/description/confirmations`, { items }, keyOf({ items }));
      next(cid, out.step);
    } catch (ex) { await catchUp(cid, ex, (s) => s.type === "CONFIRM_CONVERTED"); }
  });
}

function next(cid, step) {
  if (step.type === "RESULT") return resultScreen(cid, step.dangerNotice);
  if (step.type === "CONFIRM_CONVERTED") return confirmConverted(cid, step);
  return question(cid, step);
}

// ------------------------------------------------------------------ SCR-06 question
async function question(cid, step) {
  S.route = "consult"; consultPath(cid); mainNav();
  await showDanger(step.dangerNotice);
  const q = step.question;
  const important = q.important;
  const n = step.index || 1;
  const pct = Math.min(92, 8 + n * 7);   // indicative only: the number of questions is adaptive
  const answers = q.answerType === "NUMBER"
    ? `<div class="number-entry"><input id="num" ${NUMBER_FIELD} inputmode="numeric" enterkeyhint="done" aria-labelledby="qtext">
       <span class="muted">${esc(q.unit)}</span></div><button class="btn block lg" id="num-ok" style="margin-top:var(--s4)">${esc(t("continue"))}</button>`
    : `<div class="answers">${["YES", "NO", "UNSURE"].map((v) => `<button class="answer" data-v="${v}"><span class="dot"></span>${esc(t(v.toLowerCase()))}</button>`).join("")}</div>`;
  render(`${forChild(cid)}${important ? `<span class="tag important">${icon("alert")} ${esc(t("importantQ"))}</span>`
      : `<div class="progress"><span>${esc(t("questionOf", { n: "§" })).replace("§", `<span class="num">${n}</span>`)}</span><div class="track" aria-hidden="true"><div class="fill" style="--p:${pct}%"></div></div></div>`}
    <h1 class="question qtext" id="qtext">${esc(q.text)}</h1>${answers}<p class="error" id="err" role="alert"></p>
    ${step.canUndo ? `<div class="undo"><button class="btn quiet" id="undo">${icon("back")} ${esc(t("undo"))}</button></div>` : ""}`, { kind: "step" });
  const keyOf = keyring();
  const answer = (value, btn) => busy(btn, async () => {
    const reply = { questionCode: q.code, value };
    try {
      const out = await api("POST", `/consultations/${cid}/answers`, reply, keyOf(reply));
      next(cid, out.step);
    } catch (ex) { await catchUp(cid, ex, (s) => s.question && s.question.code === q.code); }
  });
  document.querySelectorAll("[data-v]").forEach((b) => b.onclick = () => answer(b.dataset.v, b));
  const numOk = document.getElementById("num-ok");
  if (numOk) numOk.onclick = () => {
    const days = typedNumber("num");
    if (typeof days === "number") return answer(days, numOk);
    document.getElementById("err").textContent = days === null ? "" : t("numberHelp");
    document.getElementById("num").focus();
  };
  const num = document.getElementById("num");
  if (num) num.onkeydown = (e) => { if (e.key === "Enter") numOk.click(); };   // the "OK" key of a phone keyboard
  const undo = document.getElementById("undo");
  if (undo) undo.onclick = () => busy(undo, async () => {
    try { const out = await api("POST", `/consultations/${cid}/answers/undo`, undefined, keyOf("undo")); question(cid, out.step); } catch (ex) { await catchUp(cid, ex, (s) => s.question && s.question.code === q.code); }
  });
}

// ------------------------------------------------------------------ SCR-07 / SCR-08 / SCR-10 result
const MOMENTS = [["MORNING", "morning", "sunrise"], ["MIDDAY", "midday", "sun"], ["EVENING", "evening", "sunset"], ["NIGHT", "night", "moon"]];
const MEAL = { AFTER_MEAL: "afterMeal", BEFORE_MEAL: "beforeMeal", WITH_MEAL: "withMeal" };

function doseLabel(m) {
  const slots = MOMENTS.map(([code, key, ic]) => {
    const on = (m.moments || []).includes(code);
    return `<div class="slot ${on ? "on" : ""}">${icon(ic)}<span>${esc(t(key))}</span><span class="pill" aria-hidden="true"></span></div>`;
  }).join("");
  const meal = MEAL[m.meal] ? " · " + esc(t(MEAL[m.meal])) : "";
  return `<article class="dose-label">
    <header><h3>${esc(m.label)}</h3><div><span class="amount">${esc(m.dose)}</span> <span class="per">· ${esc(t("perDay", { n: counted(m.timesPerDay, "times") }))}${meal}</span></div></header>
    <div class="day-strip" role="img" aria-label="${esc(m.schedule)}">${slots}</div>
    <footer><span>${esc(m.schedule)}</span><span>${esc(m.limits)}</span></footer></article>`;
}

/* `notice`: the danger notice of the step that ended the consultation. A sign found on the last question gets its
   one-time screen first, except when it stopped the consultation: the result is then that warning (I10-Q6). */
async function resultScreen(cid, notice) {
  S.route = "result"; setPath("/result/" + cid, { replace: /^\/(consult|start)\//.test(currentPath()) }); mainNav();
  let r;
  if (notice) showDanger({ ...notice, newSigns: [] });   // 190 / 198 at once, before the result has loaded
  try { r = await read(`/consultations/${cid}/result`); } catch (ex) { await showDanger(notice); if (unreachable(ex)) return notOpened(ex); render(`<p class="error">${esc(ex.message)}</p>`); return; }
  if (notice && r.resultType !== "REFERRAL_DANGER") await showDanger(notice);
  if (r.dangerNotice) showDanger({ ...r.dangerNotice, newSigns: [] }); else hideDanger();
  const isResult = r.resultType === "ILLNESS" || r.resultType === "UNCERTAIN";
  const remedy = (x) => `<article class="remedy"><h3>${esc(x.label)}</h3><p>${esc(x.instructions)}</p></article>`;
  const excl = (x) => `<li>${icon("ban")}<span><b>${esc(x.label)}</b><br><span class="muted">${esc(x.reason)}</span></span></li>`;
  const headline = isResult ? (r.resultType === "UNCERTAIN" ? r.stillLikely.map((s) => s.label).join(" · ") : r.illness.label) : "";
  render(`${dangerHtml(r.dangerNotice)}
    ${r.prescriptionMessage ? `<div class="alert urgent" style="margin-top:var(--s4)">${icon("info")}<div>${esc(r.prescriptionMessage)}</div></div>` : ""}
    ${!isResult ? `<div class="result-head" style="margin-top:var(--s4)"><p class="kicker">${esc(r.profileName)}</p><h1 class="illness" data-flip-id="cons-${cid}">${esc(t("rt" + r.resultType))}</h1>
       <div class="alert urgent">${icon("alert")}<div>${esc(r.message)}</div></div></div>` : `
    <section class="result-head" style="margin-top:var(--s4)" aria-labelledby="ill">
      <p class="kicker">${esc(t(r.resultType === "UNCERTAIN" ? "stillLikely" : "probable"))} · ${esc(r.profileName)}</p>
      <h1 class="illness" id="ill" data-flip-id="cons-${cid}">${esc(headline)}</h1>
      <div class="meter"><div class="track" aria-hidden="true"><div class="fill" style="width:${r.confidence}%"></div></div>
        <span class="value num">${r.confidence}${S.lang === "fr" ? "\u00a0" : ""}%</span><span class="cap">${esc(t("confidenceCap"))}</span></div>
      ${r.message ? `<div class="note info" style="margin:var(--s4) 0 0">${icon("info")}<span>${esc(r.message)}</span></div>` : ""}
      ${r.reasons.length ? `<p class="muted" style="margin-top:var(--s4)">${esc(t("why"))}</p><ul class="reasons">${r.reasons.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${(r.mentioned || []).length ? `<div class="note info" style="margin:var(--s4) 0 0">${icon("info")}<span>${esc(t("mentioned"))} <b>${r.mentioned.map(esc).join(S.lang === "ar" ? "، " : ", ")}</b>. ${esc(t("mentionedDo"))}</span></div>` : ""}
      ${(r.unexplained || []).length ? `<div class="note info" style="margin:var(--s4) 0 0">${icon("info")}<span>${esc(t("unexplained"))} <b>${r.unexplained.map(esc).join(S.lang === "ar" ? "، " : ", ")}</b>. ${esc(t("unexplainedDo"))}</span></div>` : ""}
    </section>
    <h2 class="section-title">${icon("leaf")} ${esc(t("remedies"))}</h2>
    <div class="reveal">${r.remedies.map(remedy).join("") || "<p class='muted'>—</p>"}</div>
    <h2 class="section-title">${icon("pill")} ${esc(t("medicines"))}</h2>
    <div class="reveal">${r.medicines.map(doseLabel).join("") || `<div class="note info">${icon("info")}<span>${esc(t(r.exclusions.length ? "noSafeMed" : "noMed"))}</span></div>`}</div>
    ${r.weightUncertainUsed ? `<p class="hint">${esc(t("weightUsed"))}</p>` : ""}
    ${r.uncheckedProfileItems && r.uncheckedProfileItems.length ? `<p class="hint">${esc(t("unchecked"))} ${r.uncheckedProfileItems.map(esc).join(", ")}</p>` : ""}
    ${r.exclusions.length ? `<h2 class="section-title">${icon("ban")} ${esc(t("notOffered"))}</h2><div class="panel"><ul class="excluded">${r.exclusions.map(excl).join("")}</ul></div>` : ""}
    <h2 class="section-title">${icon("clock")} ${esc(t("followUp"))}</h2><p>${esc(r.followUp)}</p>`}
    <p class="disclaimer">${esc(r.disclaimer)}<br><span class="small">${esc(t("dataVersion"))} <span class="num">${esc(r.dataVersion || "")} (${esc(r.dataStatus || "")}) · ${esc(fmtDate(r.startedAt))}</span></span></p>
    <p class="error" id="err" role="alert"></p>
    ${r.status === "AWAITING_ACK" ? `<button class="btn block lg" id="ack">${esc(t("understood"))}</button>` : `<button class="btn block lg secondary" id="home">${esc(t("newConsult"))}</button>`}`);
  // One orchestrated moment: the confidence bar fills, then the advice arrives in order (remedies first).
  if (anim() && isResult) {
    const tl = gsap.timeline({ defaults: { ease: "power3.out" } });
    tl.from(".meter .fill", { scaleX: 0, duration: 0.8 })
      .from(".reveal > *", { y: 16, autoAlpha: 0, duration: 0.4, stagger: 0.06, clearProps: "transform,opacity,visibility" }, "-=0.4");
  }
  const ack = document.getElementById("ack");
  if (ack) ack.onclick = () => busy(ack, async () => {
    try { await api("POST", `/consultations/${cid}/acknowledgement`, {}); } catch (ex) {
      if (ex.code !== "E-CONS-005") return showError("#err", ex);   // else it is done already: only its reply was lost
    }
    home();
  });
  const back = document.getElementById("home");
  if (back) back.onclick = home;
}

// ------------------------------------------------------------------ SCR-09 history
async function historyList(p) {
  if (typeof p === "string") {   // deep link: only the id is known
    p = (await read("/profiles")).items.find((x) => x.profileId === p);
    if (!p) return fromAddress(home);
  }
  S.route = "history"; setPath("/history/" + p.profileId); mainNav(); hideDanger();
  const load = (page) => read(`/profiles/${p.profileId}/consultations?page=${page}`);
  const row = (c) => {   // an unfinished or expired consultation has no result yet: its status is its title
    const status = t("status" + c.status), title = c.illness || (c.resultType ? t("rt" + c.resultType) : status);
    return `<li>
      ${c.dangerLevel !== "NONE" ? `<span class="tag important" title="${esc(t("dangerTitle"))}">${icon("alert")}</span>` : ""}
      <div class="what"><b data-flip-id="cons-${c.consultationId}">${esc(title)}</b><div class="when"><span class="num">${esc(fmtDate(c.startedAt, true))}</span>${title === status ? "" : ` · ${esc(status)}`}</div></div>
      ${c.status === "COMPLETED" || c.status === "AWAITING_ACK" ? `<button class="btn secondary" data-open="${c.consultationId}">${esc(t("open"))}</button>` : ""}
      ${c.status === "IN_PROGRESS" ? `<button class="btn" data-resume="${c.consultationId}">${esc(t("resume"))}</button>` : ""}</li>`;
  };
  let first;
  try { first = await load(1); } catch (ex) { return notOpened(ex); }
  render(`<h1>${esc(t("historyTitle"))}</h1><p class="lead history-who" data-flip-id="person-${p.profileId}">${esc(p.fullName)}</p>
    <div class="panel">${first.total ? `<ul class="history"></ul>` : `<p class="muted">${esc(t("noHistory"))}</p>`}</div>
    <p class="error" id="err" role="alert"></p>
    <div class="actions"><button class="btn secondary" id="more" hidden>${esc(t("showMore"))}</button>
      <button class="btn secondary" id="back">${icon("back")} ${esc(t("back"))}</button></div>`);
  const list = document.querySelector(".history"), more = document.getElementById("more");
  let page = 0;
  const add = (data) => {
    page = data.page;
    list.insertAdjacentHTML("beforeend", data.items.map(row).join(""));
    more.hidden = page * data.pageSize >= data.total;
  };
  if (list) {
    add(first);
    list.addEventListener("click", (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.resume) return beforeWeStart(p);   // the same checks as a start: the profile may have changed
      flipFrom(b.closest("li").querySelector("[data-flip-id]")); resultScreen(b.dataset.open);
    });
  }
  more.onclick = () => busy(more, async () => { try { add(await load(page + 1)); } catch (ex) { showError("#err", ex); } });
  document.getElementById("back").onclick = home;
}

// ------------------------------------------------------------------ SCR-11 settings
function settings() {
  S.route = "settings"; setPath("/settings"); mainNav(); hideDanger();
  render(`<h1>${esc(t("settings"))}</h1>
    <div class="panel"><span class="label">${esc(t("email"))}</span><p style="margin:0">${esc(S.me && S.me.email)}</p>
      <span class="label" style="margin-top:var(--s4)">${esc(t("language"))}</span>${langSwitch().replace('class="lang-switch"', 'class="lang-switch" style="border:0;margin-top:0;padding-top:0"')}</div>
    <div class="panel"><h2 class="panel-title">${esc(t("passwordShort"))}</h2><p class="muted">${esc(t("pwPanel"))}</p>
      <button class="btn secondary" id="change-pw">${esc(t("changePw"))}</button><p class="error" id="pw-err" role="alert"></p></div>
    <div class="panel"><h2 class="panel-title">${esc(t("consentTitle"))}</h2>
      ${S.me && S.me.consentActive ? `<p class="muted" style="margin-bottom:0">${esc(t("consentOn"))}</p>` : `<p class="muted">${esc(t("consentMissing"))}</p><p class="error" id="consent-err" role="alert"></p><button class="btn" id="consent">${esc(t("giveConsent"))}</button>`}</div>
    <div class="panel"><h2 class="panel-title">${esc(t("deleteAccount"))}</h2><p class="muted">${esc(t("deleteHelp"))}</p>
      ${passwordField("passwordShort", "current-password")}<p class="error" id="err" role="alert"></p>
      <button class="btn danger" id="del">${esc(t("deleteAccount"))}</button></div>`);
  bindLang(() => { mainNav(); settings(); });
  bindConsent(settings);
  const change = document.getElementById("change-pw");
  change.onclick = () => busy(change, async () => {
    try { reset(S.me.email, await api("POST", "/auth/password-reset-requests", { email: S.me.email })); } catch (ex) { showError("#pw-err", ex); }
  });
  const del = document.getElementById("del");
  del.onclick = () => busy(del, async () => {
    try { await api("DELETE", "/me", { password: document.getElementById("pw").value }); logout(); signup(); } catch (ex) { showError("#err", ex); }
  });
}


// ------------------------------------------------------------------ pass 4: cursor and magnetic buttons
/* One cursor element, fine pointers only, transform-only with a 0.15 lerp driven by gsap.ticker (no layout reads per
   frame). It grows over interactive elements and steps aside over text fields so the native caret and selection stay.
   Magnetic pull (max 16 px) on primary and large buttons; never on touch, reduced motion, disabled or placeholder links. */
function initPointerCraft() {
  const fine = window.matchMedia("(pointer: fine)").matches;
  if (!fine || reduceMotion() || !window.gsap) return;
  const dot = document.createElement("div");
  dot.className = "cursor";
  dot.setAttribute("aria-hidden", "true");
  document.body.appendChild(dot);
  document.documentElement.classList.add("has-cursor");
  const pos = { x: innerWidth / 2, y: innerHeight / 2 }, target = { x: pos.x, y: pos.y };
  let shown = false;
  window.addEventListener("pointermove", (e) => {
    target.x = e.clientX; target.y = e.clientY;
    if (!shown) { shown = true; pos.x = target.x; pos.y = target.y; dot.classList.add("on"); }
  }, { passive: true });
  document.addEventListener("pointerleave", () => { shown = false; dot.classList.remove("on"); });
  gsap.ticker.add(() => {
    pos.x += (target.x - pos.x) * 0.15;
    pos.y += (target.y - pos.y) * 0.15;
    dot.style.transform = `translate3d(${pos.x}px, ${pos.y}px, 0)`;
  });
  const INTERACTIVE = "a[href], button:not(:disabled), [role=button], label.chip, label.check, .seg label, select";
  const TEXT = "input:not([type=checkbox]):not([type=radio]), textarea, [contenteditable]";
  document.addEventListener("pointerover", (e) => {
    const el = e.target;
    dot.classList.toggle("text", !!el.closest(TEXT));
    dot.classList.toggle("link", !el.closest(TEXT) && !!el.closest(INTERACTIVE));
    dot.classList.toggle("danger", !!el.closest(".signal, .btn.danger, .tel"));
  });

  // magnetic pull: delegated, so it works for every screen without re-binding
  const MAG = ".btn.lg:not(:disabled):not([aria-busy=true]), .btn:not(.secondary):not(.quiet):not(:disabled), .numbers a";
  let active = null, mx = null, my = null;
  const release = () => {
    if (!active) return;
    gsap.to(active, { x: 0, y: 0, duration: 0.5, ease: "power3.out" });   // spring back
    active = null;
  };
  document.addEventListener("pointermove", (e) => {
    const el = e.target.closest && e.target.closest(MAG);
    if (el !== active) { release(); if (el) { active = el; mx = gsap.quickTo(el, "x", { duration: 0.35, ease: "power3.out" }); my = gsap.quickTo(el, "y", { duration: 0.35, ease: "power3.out" }); } }
    if (!active) return;
    const r = active.getBoundingClientRect();   // one read per pointer event, not per frame
    const dx = (e.clientX - (r.left + r.width / 2)) / (r.width / 2);
    const dy = (e.clientY - (r.top + r.height / 2)) / (r.height / 2);
    mx(Math.max(-1, Math.min(1, dx)) * 16);
    my(Math.max(-1, Math.min(1, dy)) * 10);
  }, { passive: true });
  document.addEventListener("pointerdown", () => { if (active) gsap.to(active, { x: 0, y: 0, duration: 0.15 }); });
}

/* Dev-only frame meter: open /?fps=1, then scroll the hero and the notice section once each.
   It shows, per section, the LONGEST frame and the number of DROPPED frames (longer than 1.5 x the screen's
   normal frame time, measured on load). Press R to reset. Average fps is deliberately not shown: it hides jank. */
function initFrameMeter() {
  if (!new URLSearchParams(location.search).has("fps")) return;
  const box = document.createElement("div");
  box.className = "fps-meter";
  box.setAttribute("aria-hidden", "true");
  document.body.appendChild(box);
  const stats = {};
  const samples = [];
  let budget = 0, last = performance.now();
  let current = "other";   // which section fills the screen, from an IntersectionObserver (no layout reads per frame)
  const io = new IntersectionObserver((entries) => entries.forEach((e) => {
    const name = e.target.classList.contains("hero2") ? "hero" : "notice";
    if (e.isIntersecting) current = name; else if (current === name) current = "other";
  }), { rootMargin: "-45% 0px -45% 0px" });
  const watch = () => document.querySelectorAll(".hero2, .notice-ch").forEach((el) => io.observe(el));
  watch();
  new MutationObserver(watch).observe(document.getElementById("app"), { childList: true });
  const section = () => current;
  const reset = () => { for (const k of Object.keys(stats)) delete stats[k]; };
  window.addEventListener("keydown", (e) => { if (e.key === "r" || e.key === "R") reset(); });
  const tick = (now) => {
    const dt = now - last; last = now;
    if (!budget) {   // learn the screen's frame time from the first 60 frames (60 Hz → 16.7 ms, 120 Hz → 8.3 ms)
      samples.push(dt);
      if (samples.length === 60) budget = samples.sort((x, y) => x - y)[30];
    } else {
      const k = section();
      const s = stats[k] || (stats[k] = { longest: 0, dropped: 0, frames: 0 });
      s.frames++;
      if (dt > s.longest) s.longest = dt;
      if (dt > budget * 1.5) s.dropped++;
      box.textContent = `frame ${budget.toFixed(1)} ms · ` + ["hero", "notice"].map((n) => stats[n]
        ? `${n}: longest ${stats[n].longest.toFixed(0)} ms, dropped ${stats[n].dropped}/${stats[n].frames}` : `${n}: —`).join(" · ");
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

/* A failed first request does not end the sign-in: the tokens are kept, and the sign-up page is not shown. */
async function openCurrent() {
  const path = currentPath();
  try { await applyPath(path); } catch (ex) {
    if (!S.token) { NAV.kind = "initial"; signup(); return; }
    notOpened(ex);
  }
}

const ROUTES = { home, settings, logout, login, signup };

// ------------------------------------------------------------------ start
(async function boot() {
  setLang(S.lang);
  history.scrollRestoration = "manual";
  initFrameMeter();
  whenMotionReady(() => {
    if (window.gsap) gsap.registerPlugin(...[window.Flip, window.ScrollTrigger].filter(Boolean));
    initPointerCraft();
  });
  document.getElementById("draft-banner").hidden = false; // until /health confirms VALIDATED data
  NAV.kind = "initial";
  await openCurrent();
})();
