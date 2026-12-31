# Sahti — User guide

> **Demo version.** The medical data in this version is **a draft written for the course demo. No pharmacist has checked it**. Every screen says so in a black banner at the top. Do not use it to treat a real illness.

Sahti helps an adult in Tunisia deal with a common minor illness, for themselves or for their child (2–17 years). You describe how you feel; Sahti asks a few questions, suggests the likely illness, and shows **natural remedies first**, then **over-the-counter medicines with the exact dose for your profile**. Whenever something looks serious, unclear or outside what Sahti covers, it tells you to see a doctor.

The app is in **French** or **Modern Standard Arabic** (right-to-left). The screenshots below are the French version on a phone-sized screen.

**Contents:** [1. Create your account](#1-create-your-account) · [2. Your profile and your children's](#2-your-profile-and-your-childrens) · [3. Run a consultation](#3-run-a-consultation) · [4. Danger notices](#4-danger-notices) · [5. Read the result](#5-read-the-result) · [6. History](#6-history) · [7. Settings, language and deleting your account](#7-settings-language-and-deleting-your-account) · [8. What Sahti will never do](#8-what-sahti-will-never-do) · [9. Questions](#9-questions)

---

## 1. Create your account

1. Open the app. Choose **FR** or **عربي** at the top; you can change it later.
2. Press **Créer mon compte** (Create my account).
3. Enter an email and a password of at least 8 characters. Check the email: a code is sent there if you forget your password. Very common passwords, such as `12345678`, are refused.
4. Confirm that you are **18 or older**. Sahti is for adults; a parent uses it for a child.
5. Read and accept the **consent** (your health information is stored, encrypted, so the advice fits you) and the **disclaimer** (Sahti does not replace a doctor).

| Landing page | Sign-up |
|---|---|
| ![Landing page](images/user-guide/01_landing.jpg) | ![Sign-up form](images/user-guide/02_signup.jpg) |

*On a phone,* "Add to Home Screen" in the browser's menu gives Sahti its own icon.

Next time, press **Se connecter** (Log in).

**You forgot your password?** Under the login form, press **Mot de passe oublié ?**, enter your email and press **Recevoir le code**. You get a code of 8 digits, valid for 15 minutes. Type it with your new password. Your profiles and past consultations are still there, and every device is signed out.

![Forgotten password](images/user-guide/15_forgot_password.jpg)

*Demo:* unless a mailbox is set, no email is sent, so any address works (for example `you@example.tn`). The message with the code is then in the folder `outbox` on the computer that runs Sahti.

## 2. Your profile and your children's

Sahti checks every medicine against the profile of the person who is ill, so fill it in carefully.

- **Your own profile:** date of birth, sex, weight, and, for a woman aged 12–55, pregnancy and breastfeeding.
- **Lifestyle:** smoking and alcohol use.
- **Health lists:** allergies, chronic illnesses and the medicines you take now. Tick a common one, or type a name, a brand or an abbreviation ("Doliprane", "HTA", "السكري") and tap the right suggestion. You can type several, separated by commas.
  - An item that Sahti does not recognise is kept, and the form says so. Sahti **will not suggest any medicine** while it is there, because it cannot check medicines against it. The same goes for an item that it recognises but that *"a pharmacist must still check"*. Most remedies are still shown.
  - Tick **"None"** when you have none.
- **To delete one profile:** press **Modifier** (Edit), then **Supprimer ce profil** (Delete this profile) at the bottom, and confirm. Its consultations are deleted with it.
- **A child (2–17):** press **Ajouter un enfant** (Add a child). The child's **weight is required**, because it chooses the dose.
  - The app asks *"Are you sure of this weight?"*. If you are not sure, Sahti uses the dose for a lighter child, so the dose can never be too high.
- **A baby under 2** can be saved, but Sahti always says to see a doctor: babies are too fragile for self-care advice.

The home screen asks **"Qui ne se sent pas bien ?"** (Who is not feeling well?). Each person has three buttons: **Je me sens malade** (I feel sick), **Historique** (History) and **Modifier** (Edit).

![Home screen](images/user-guide/03_home.jpg)

## 3. Run a consultation

1. On the home screen, press **Je me sens malade** under the person who is ill.
2. **Before we start.** Sahti re-checks anything that may have changed, such as pregnancy or weight. Answer honestly; *"Je ne sais pas"* (I don't know) is treated as "yes" for safety.
3. **Describe how you feel, in your own words** (optional). Write a sentence such as *« J'ai mal à la gorge et de la fièvre depuis 2 jours, je ne tousse pas »*. Don't write names, addresses or phone numbers. If you do, Sahti takes out the phone numbers, the email addresses and the first names it knows before it reads the sentence. An illness, an allergy or a medicine that you write (*« je suis diabétique »*) counts for this result, and so does a temperature (*« 39,5 »*). Or press **Passer — posez-moi des questions** (Skip — ask me questions).
4. **Check what Sahti understood.** Untick anything that is wrong. Only the answers you leave ticked are used.
5. **Answer the questions**, one at a time: **Oui / Non / Je ne sais pas**, or a number such as days. The first questions check for **danger signs**. A question that your answers already settle is not asked. You can go back one question at any time.
6. Sahti stops when it is confident enough, and shows the result.

| Before we start | Your own words | "Did we understand?" | A question |
|---|---|---|---|
| ![Before we start](images/user-guide/04_before_start.jpg) | ![Own words](images/user-guide/05_own_words.jpg) | ![Confirm](images/user-guide/06_confirm_understood.jpg) | ![Question](images/user-guide/07_question.jpg) |

If you lose the connection, your answers are saved: tap **Reprendre** (Resume) on the home screen and continue. An answer that could not be sent was checked by nobody, so the app then shows **190** and **198**: if it is urgent, call and do not wait. A consultation left unfinished for **24 hours** expires, and the app tells you once. It is deleted 30 days later.

## 4. Danger notices

If an answer shows a danger sign, a notice appears at once. It says which sign was found:

- **URGENT — "Consultez un médecin"** (see a doctor soon).
- **EMERGENCY — "Cette situation est dangereuse"** with two call buttons: **190 (SAMU)** and **198 (Civil protection)**.

**Some signs can be fatal:** trouble breathing, chest pain on effort, a stiff neck, a sudden very strong headache, confusion, a swollen face or tongue, a rash all over the body or fainting, coughing up or vomiting blood. If your own words mention them, Sahti also asks about signs of a stroke, convulsions, a dangerous product or too much medicine, and thoughts of dying or self-harm. If you answer *yes* or *I don't know* to one of these, **the consultation ends there**: call 190 or 198, or go to the emergency department. Sahti gives no remedy and no medicine.

After any other sign, press **Je continue** (I continue) to go on. The notice **stays at the top of every screen and on the result**; going back does not remove it. Sahti still shows advice, but **the notice comes first: see a doctor.**

| A sign that can be fatal | Another sign: the result, with the notice above it |
|---|---|
| ![Emergency ending](images/user-guide/11_danger_notice.jpg) | ![Result under a danger notice](images/user-guide/12_result_with_notice.jpg) |

## 5. Read the result

From top to bottom:

1. **Cause probable** (likely cause), **Sahti's confidence level** (for example 85 %) and **Pourquoi** (why): the answers that weighed most. Two notes can follow:
   - *« Vous avez aussi écrit : Diabète »*: what Sahti read in your words and used for this result. Add it to the profile if it is right.
   - *« Ce résultat n'explique pas : Selles liquides »*: a symptom that does not belong to this illness. If it bothers you, start another consultation or ask a doctor.
2. **Natural remedies, to try first** (rest, drinking, honey and lemon…). A remedy that is not safe for this person is not shown, for example steam for a young child.
3. **Over-the-counter medicines.** Each one shows:
   - the **exact dose** (for example "2 comprimés");
   - **how many times a day** and **when**: morning, noon, evening or night, before or after meals;
   - the **minimum hours between two doses** and the **maximum number of days**.
4. **Excluded medicines**, with the reason. For example: *"you already take this active ingredient"*, an allergy, a chronic illness, or pregnancy.
5. **Suivi** (follow-up): when to see a doctor if you are not better.

Other results you may see:

- **Uncertain** (confidence below 60 %): Sahti only suggests what is safe for *every* illness it still considers likely.
- **Out of scope**, or a child **under 2**: "see a doctor", with no medicine.
- **"A prescription may be needed"**: see a doctor. Sahti never names a prescription medicine.
- **"No safe medicine"**: ask a pharmacist; only safe remedies are shown.

| Result (French) | Result (Arabic) |
|---|---|
| ![Result](images/user-guide/08_result.jpg) | ![Result in Arabic](images/user-guide/13_result_arabic.jpg) |

## 6. History

Press **Historique** under a person to see their past consultations, newest first. Press **Ouvrir** (Open) to read one again. Past results are read-only. A result is kept in the language it was given in, even if you change the app's language later.

![History](images/user-guide/09_history.jpg)

## 7. Settings, language and deleting your account

Open the **gear icon** at the top.

- **Langue** (language): Français or العربية. In Arabic the whole app is right-to-left; numbers stay as 0–9.
- **Mot de passe** (password): press **Changer le mot de passe** to receive a code and choose a new one.
- **Accord pour vos données de santé** (consent): says whether you gave it. To take it back, delete the account.
- **Supprimer mon compte** (delete my account): enter your password to confirm. Your account, every profile and every consultation are deleted for good.

| Settings | Home in Arabic |
|---|---|
| ![Settings](images/user-guide/10_settings.jpg) | ![Home in Arabic](images/user-guide/14_home_arabic.jpg) |

## 8. What Sahti will never do

- Name or dose a **prescription medicine**, including antibiotics.
- **Calculate** a dose. Every dose comes from a checked table by age and weight.
- Let the AI choose a medicine. The AI only reads your words and asks questions; a fixed rules engine checks every medicine against your profile.
- Hide a danger notice once it has been shown.
- Send your text or health data to an outside AI service.

## 9. Questions

- **Is my data private?** Your email and health information are encrypted in the database, your password is never stored as you typed it, and logs never contain your name, email or answers. You can delete everything at any time (§7).
- **I asked for a code and nothing came.** Look in the spam folder and check the email you typed. For your privacy, this screen does not say whether an email has an account.
- **Can I trust the doses?** Not in this demo: the data is a draft that no pharmacist has checked, and it is marked DRAFT. In the real version, a pharmacist validates every dose and rule before it is switched on.
- **Can I use Sahti for a baby?** No. Under 2 years, always see a doctor.
- **Darija, English, voice?** Not in this version.

---

*For developers:* how to run the app is in the [README](../README.md); the screenshots were taken with `scripts/capture_user_guide.js`.
