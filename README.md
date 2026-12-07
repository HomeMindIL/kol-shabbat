# Kol Shabbat · קול שבת

A Home Assistant integration that reads the weekly Torah portion aloud before Shabbat, as a short story for the whole family, together with this week's candle-lighting and havdalah times.

[עברית](#עברית) · [English](#english)

---

## עברית

### מה זה עושה

לפני כל שבת הבית מכריז ברמקולים:

> שבת שלום! זו שבת חנוכה. בערב שבת מדליקים קודם את נרות החנוכה, ורק אחר כך את נרות השבת. פרשת מקץ. פרעה חולם על שבע פרות רזות… הדלקת הנרות ביום שישי בשעה 16:20. צאת השבת בשעה 17:21. שבת שלום ומבורך!

- **סיפור קצר לכל פרשה**, כחצי דקה, בשפה שמתאימה גם לילדים. סיפור בלבד, בלי דרשות. כשיש פרשות מחוברות, שני סיפורים קצרים.
- **זמני הדלקת נרות וצאת השבת**, מחושבים לפי מיקום הבית לכל שנה, בלי חיבור לשום אתר.
- **חגים**: בשבת שהיא חג או חול המועד נשמע סיפור החג במקום הפרשה. כשהחג צמוד לשבת, ההכרזה מגיעה לפני הדלקת הנרות הראשונה ומספרת על שניהם.
- **שבתות מיוחדות**: שובה, שירה, שקלים, זכור, פרה, החודש, הגדול, חזון, נחמו, שבת חנוכה, ראש חודש ושבת מברכים (עם שם החודש והימים).
- **בלי לגעת במה שמתנגן**: כל רמקול חוזר אחרי ההכרזה למה שניגן ולעוצמה שהייתה.
- **התראה לטלפון** עם הטקסט המלא, למי שאין רמקולים או רוצה לקרוא.

### מה צריך

1. הום אסיסטנט בגרסה 2025.10 ומעלה.
2. האינטגרציה הרשמית **Google Gemini** (שם האינטגרציה בהום אסיסטנט: Google Generative AI). צריך מפתח חינמי מ־Google AI Studio. הקול העברי שנבחר הוא Sulafat.
3. רמקולים בהום אסיסטנט (סונוס, גוגל ועוד), או אפליקציית הום אסיסטנט בטלפון.

לא צריך להתקין לוח עברי. אם האינטגרציה Jewish Calendar כבר מותקנת, קול שבת משתמש בהגדרות שלה (מיקום, דקות לפני השקיעה, חוץ לארץ).

### התקנה

1. ב־HACS: שלוש נקודות ← Custom repositories ← מוסיפים את כתובת המאגר הזה, סוג Integration.
2. מורידים את Kol Shabbat ומפעילים מחדש את הום אסיסטנט.
3. הגדרות ← מכשירים ושירותים ← הוספת אינטגרציה ← Kol Shabbat.
4. **שלב 1, מתי**: רואים את שעת הדלקת הנרות של השבוע ובוחרים כמה זמן לפניה להכריז (15 עד 120 דקות, ברירת מחדל שעה).
5. **שלב 2, איפה**: הרמקולים כבר מסומנים (בלי טלוויזיות וחדרי שינה), בוחרים טלפונים אם רוצים, ועוצמה אחת לכולם או עוצמה לכל רמקול.

אפשר לשנות הכול אחר כך בכפתור "הגדרות" של האינטגרציה.

### ישויות

| ישות | מה היא |
|---|---|
| ההכרזה הבאה | מתי ההכרזה הקרובה, ובמאפיינים: שש השבתות הבאות |
| פרשת השבוע | שם הפרשה או החג, ובמאפיין `text` הטקסט המלא |
| הדלקת נרות | זמן הדלקת הנרות הקרוב |
| צאת השבת | זמן צאת השבת הקרוב |
| הכרזות שבועיות | מתג להפעלה וכיבוי |
| השמע עכשיו | כפתור שמשמיע את ההכרזה של השבוע מיד |

### מכסת הקול החינמית

במפתח החינמי של ג׳מיני יש מכסה של כעשר הקראות ביום. קול שבת מייצר את ההקראה **פעם אחת בשבוע**, ביום שלפני הדלקת הנרות בצהריים, ושומר אותה. ההשמעה בשישי וכל לחיצה על "השמע עכשיו" משתמשות בקובץ השמור. אם ההכנה נכשלת, יש ניסיון חוזר, ואם גם הוא נכשל מופיעה התראה בהום אסיסטנט.

### פרטיות

הכול מחושב בבית. הדבר היחיד שיוצא מהבית הוא טקסט ההכרזה, שנשלח לגוגל כדי להפוך לקול.

### הסיפורים

הסיפורים נכתבו במיוחד לפרויקט הזה, נבדקו מול הפסוקים, ונמצאים בקובץ אחד: `custom_components/kol_shabbat/data/stories_he.json`. לכל פרשה יש גם טווח פסוקים. מצאתם טעות או ניסוח שאפשר לשפר? פתחו Issue.

---

## English

### What it does

Before every Shabbat the house announces, on the speakers you choose, a ~30-second story of this week's Torah portion (in Hebrew), the candle-lighting time and the havdalah time.

- One short, family-friendly story per portion (narrative only). Combined portions get two short stories.
- Candle-lighting and havdalah times computed locally for any year with [hdate](https://github.com/py-libhdate/py-libhdate). No calendar website, no extra integration.
- Festivals: when Shabbat is a festival or Chol HaMoed, the festival story replaces the portion. When a festival touches Shabbat, the announcement comes before the first candle lighting and covers both.
- Special Shabbatot: Shuva, Shira, Shekalim, Zachor, Parah, HaChodesh, HaGadol, Chazon, Nachamu, Shabbat Chanukah, Rosh Chodesh and Shabbat Mevarchim (with the month and days).
- Speakers return to whatever they were playing, at the previous volume (Sonos snapshot/restore; announce mode or volume restore for other players).
- Optional phone notification with the full text.

### Requirements

1. Home Assistant 2025.10 or newer.
2. The official **Google Gemini** integration (Google Generative AI) with a free Google AI Studio API key. The Hebrew voice used is *Sulafat*.
3. Speakers in Home Assistant, or the Home Assistant companion app on a phone.

The Jewish Calendar integration is **not** required. If it is set up, Kol Shabbat reuses its settings (location, candle-lighting minutes, diaspora). Otherwise it uses your home location: 18 minutes before sunset, 40 in Jerusalem.

### Install

1. HACS → ⋮ → Custom repositories → add this repository as an *Integration*.
2. Download **Kol Shabbat**, then restart Home Assistant.
3. Settings → Devices & services → Add integration → **Kol Shabbat**.
4. **Step 1, when**: see this week's candle-lighting time and pick how long before it to announce (15–120 minutes, default 60).
5. **Step 2, where**: speakers are pre-selected (TVs and bedrooms excluded); add phones if you want; one volume for all speakers or one per speaker.

Everything can be changed later with the integration's **Configure** button.

### Entities

| Entity | Meaning |
|---|---|
| Next announcement | When the coming announcement plays; attributes list the next six Shabbatot |
| This week | Portion or festival name; the full text is in the `text` attribute |
| Candle lighting | The coming candle-lighting time |
| Havdalah | The coming havdalah time |
| Weekly announcements | On/off switch |
| Play now | Plays this week's announcement immediately |

### Free voice quota

The free Gemini key allows about ten text-to-speech requests a day. Kol Shabbat creates the audio **once a week** (noon on the day before candle lighting) and keeps it in the Home Assistant TTS cache, so the Friday announcement and every *Play now* reuse the same file. If preparing fails it retries, and if it still fails you get a notification in Home Assistant. Phones still receive the text.

### Privacy

All calculations run locally. Only the announcement text leaves your home: it is sent to Google to be turned into speech.

### Stories

The stories were written for this project and checked against the verses. They live in one file, `custom_components/kol_shabbat/data/stories_he.json`, each with its verse range. Corrections and better wording are welcome. Please open an issue.

### Development

```bash
pip install pytest "hdate[astral]==1.2.2"
pytest tests/test_engine.py          # calendar and text engine, no Home Assistant needed
pip install pytest-homeassistant-custom-component
pytest                               # everything, including the setup flow
```

## License

MIT. See [LICENSE](LICENSE).
