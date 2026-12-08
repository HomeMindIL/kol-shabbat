# Kol Shabbat · קול שבת

<img src="custom_components/kol_shabbat/brand/icon.png" width="96" align="right" alt="">

**Your home tells the weekly Torah portion, before every Shabbat.**

A Home Assistant integration that plays a short, family-friendly story of the weekly Torah portion (in Hebrew) on your speakers before Shabbat, together with this week's candle-lighting and havdalah times.

[עברית](#עברית) · [English](#english) · [מדריך התקנה מלא בעברית](https://homemindil.github.io/kol-shabbat/)

---

<div dir="rtl">

## ⁧עברית⁩

⁧**הבית מספר את פרשת השבוע – לפני כל שבת.**⁩

### ⁧מה שומעים⁩

⁧לפני כל שבת, בשעה שבוחרים, הרמקולים בבית משמיעים:⁩

> ⁧שבת שלום! זו שבת חנוכה. בערב שבת מדליקים קודם את נרות החנוכה, ורק אחר כך את נרות השבת. פרשת מקץ. פרעה חולם על שבע פרות רזות… הדלקת הנרות ביום שישי בשעה 16:20. צאת השבת בשעה 17:21. שבת שלום ומבורך!⁩

- ⁧**סיפור קצר לכל פרשה**, כחצי דקה, בשפה שמתאימה גם לילדים. סיפור בלבד, בלי דרשות. כשיש פרשות מחוברות, שני סיפורים קצרים.⁩
- ⁧**זמני הדלקת נרות וצאת השבת**, מחושבים לפי מיקום הבית לכל שנה, בלי חיבור לשום אתר.⁩
- ⁧**חגים**: בשבת שהיא חג או חול המועד נשמע סיפור החג במקום הפרשה. כשהחג צמוד לשבת, ההכרזה מגיעה לפני הדלקת הנרות הראשונה ומספרת על שניהם.⁩
- ⁧**שבתות מיוחדות**: שובה, שירה, שקלים, זכור, פרה, החודש, הגדול, חזון, נחמו, שבת חנוכה, ראש חודש ושבת מברכים (עם שם החודש והימים).⁩
- ⁧**בלי לגעת במה שמתנגן**: כל רמקול חוזר אחרי ההכרזה למה שניגן ולעוצמה שהייתה.⁩
- ⁧**התראה לטלפון** עם הטקסט המלא, למי שלא בבית או רוצה לקרוא.⁩

### ⁧מה צריך⁩

1. ⁧הום אסיסטנט בגרסה 2025.10 ומעלה, עם חנות הקהילה (בגרסאות חדשות: Marketplace).⁩
2. ⁧האינטגרציה **Google Gemini** עם מפתח חינמי מ־Google AI Studio. ממנה מגיע הקול העברי. מי שכבר משתמש בה לא צריך לעשות כלום: קול שבת מוצא אותה לבד ומראה זאת במסך הראשון.⁩
3. ⁧רמקולים בהום אסיסטנט (סונוס, גוגל ועוד), או אפליקציית הום אסיסטנט בטלפון.⁩

⁧לא צריך להתקין לוח עברי. אם האינטגרציה Jewish Calendar כבר מותקנת, קול שבת משתמש בהגדרות שלה.⁩

### ⁧התקנה בקצרה⁩

1. ⁧**Settings ← Marketplace ← Add from link**, מדביקים את כתובת המאגר הזה ולוחצים Add. בפעם הראשונה החנות מבקשת לחבר חשבון גיטהאב חינמי עם קוד של 8 תווים. כשמופיעה ההודעה שהחיבור הצליח, לוחצים Close ושוב Add. החלון נסגר לבד, ועדיין לא הותקן כלום.⁩
2. ⁧לוחצים על **Kol Shabbat** בראש החנות ואז **Install**. מסך ההגדרה נפתח מיד, בלי הפעלה מחדש.⁩
3. ⁧**מתי**: רואים את שעת הדלקת הנרות של השבוע ושורה שמאשרת שהקול של ג׳מיני נמצא. בוחרים כמה זמן לפני הדלקת הנרות להכריז (15 עד 120 דקות, ברירת מחדל שעה).⁩
4. ⁧**איפה**: הרמקולים כבר מסומנים. טלוויזיות וחדרי שינה לא מסומנים, והמסך כותב את שמם. מוסיפים טלפונים אם רוצים.⁩
5. ⁧**עוצמה**: מחוון לכל רמקול, ברירת מחדל 40%. אחרי ההכרזה כל רמקול חוזר לעוצמה שהייתה לו.⁩
6. ⁧בחלון של הום אסיסטנט "Name and assign" לא צריך אזור: לוחצים **Skip and finish**.⁩

⁧כל צעד, עם מה שרואים על המסך, ב[מדריך ההתקנה המלא](https://homemindil.github.io/kol-shabbat/). בגרסאות ישנות של HACS ההוספה היא דרך Custom repositories, ואחרי ההורדה צריך הפעלה מחדש.⁩

### ⁧אילו רמקולים עובדים⁩

⁧קול שבת צריך רמקול שיודע לנגן קובץ קול. מסך ההגדרה מציע רק רמקולים כאלה, וכותב בשם את אלה שלא נתמכים.⁩

| ⁧רמקול⁩ | ⁧מה קורה⁩ |
|---|---|
| ⁧סונוס, גוגל נסט והום, הומפוד, ורוב הרמקולים שמחוברים להום אסיסטנט⁩ | ⁧נתמכים ומסומנים מראש⁩ |
| ⁧רמקולים בחדרי שינה ובחדרי ילדים⁩ | ⁧מוצעים, אבל לא מסומנים מראש⁩ |
| ⁧טלוויזיות וממירי סטרימינג⁩ | ⁧לא מוצעים. טלוויזיה עם כרומקאסט מוצעת בלי סימון⁩ |
| ⁧רמקולי אלכסה ומגברים שלא מנגנים קובץ⁩ | ⁧לא נתמכים, והמסך כותב את שמם. אפשר לבחור במקומם התראה לטלפון⁩ |

### ⁧מה רואים בהום אסיסטנט⁩

| ⁧ישות⁩ | ⁧מה היא⁩ |
|---|---|
| ⁧ההכרזה הבאה⁩ | ⁧יום ושעה, למשל "שישי 15:17". במאפיינים: שש השבתות הבאות⁩ |
| ⁧פרשת השבוע⁩ | ⁧שם הפרשה או החג, והטקסט המלא במאפיין⁩ |
| ⁧הדלקת נרות⁩ | ⁧יום ושעה, למשל "שישי 16:17"⁩ |
| ⁧צאת השבת⁩ | ⁧יום ושעה, למשל "שבת 17:16"⁩ |
| ⁧קול ההכרזה⁩ | ⁧מוכן / ממתין להכנה / המכסה היומית נגמרה / שגיאה / ג׳מיני לא נמצא⁩ |
| ⁧הכרזות שבועיות⁩ | ⁧מתג להפעלה וכיבוי⁩ |
| ⁧השמע עכשיו⁩ | ⁧כפתור שמשמיע את ההכרזה של השבוע מיד⁩ |

### ⁧המכסה החינמית של גוגל⁩

⁧המפתח החינמי מאפשר כעשר הקראות ביום. קול שבת מכין את ההקראה **פעם אחת בשבוע**, בצהרי היום שלפני הדלקת הנרות, ושומר אותה. ההשמעה בשישי וכל לחיצה נוספת על "השמע עכשיו" משתמשות בקובץ השמור. רק ההכנה הראשונה של כל שבוע עולה הקראה אחת.⁩

⁧אם המכסה נגמרה, מופיעה התראה שמסבירה שהיא מתחדשת בכל יום בסביבות 10:00 בבוקר, שהטלפונים קיבלו את הטקסט, ושההכרזה של שישי תנסה שוב בעצמה.⁩

### ⁧פרטיות⁩

⁧הכול מחושב בבית. הדבר היחיד שיוצא מהבית הוא טקסט ההכרזה, שנשלח לגוגל כדי להפוך לקול.⁩

### ⁧הסיפורים⁩

⁧הסיפורים נכתבו במיוחד לפרויקט הזה, נבדקו מול הפסוקים, ונמצאים בקובץ אחד בתיקייה data. לכל פרשה יש גם טווח פסוקים. מצאתם טעות או ניסוח שאפשר לשפר? פתחו Issue.⁩

</div>

---

## English

**Your home tells the weekly Torah portion, before every Shabbat.**

### What you hear

Before every Shabbat, at the time you choose, your speakers play a ~30-second story of this week's Torah portion (in Hebrew), then the candle-lighting and havdalah times.

- One short, family-friendly story per portion (narrative only). Combined portions get two short stories.
- Candle-lighting and havdalah times computed locally for any year with [hdate](https://github.com/py-libhdate/py-libhdate). No calendar website, no extra integration.
- Festivals: when Shabbat is a festival or Chol HaMoed, the festival story replaces the portion. When a festival touches Shabbat, the announcement comes before the first candle lighting and covers both.
- Special Shabbatot: Shuva, Shira, Shekalim, Zachor, Parah, HaChodesh, HaGadol, Chazon, Nachamu, Shabbat Chanukah, Rosh Chodesh and Shabbat Mevarchim (with the month and days).
- Speakers return to whatever they were playing, at the previous volume (Sonos snapshot/restore; announce mode or volume restore for other players).
- Optional phone notification with the full text.

The setup screens are in Hebrew or English, following your Home Assistant language. The announcement is always in Hebrew.

### Requirements

1. Home Assistant 2025.10 or newer, with the community store (HACS, called **Marketplace** in recent versions).
2. The official **Google Gemini** integration with a free [Google AI Studio](https://aistudio.google.com/apikey) API key. It provides the Hebrew voice (*Sulafat*). If you already use it, there is nothing to do: the first setup screen confirms it was found.
3. Speakers in Home Assistant, or the Home Assistant companion app on a phone.

The Jewish Calendar integration is **not** required. If it is set up, Kol Shabbat reuses its settings (location, candle-lighting minutes, diaspora). Otherwise it uses your home location: 18 minutes before sunset, 40 in Jerusalem.

### Install in short

1. **Settings → Marketplace → Add from link**, paste this repository's address, press **Add**. The first time, the store asks you to connect a free GitHub account with an 8-character code. When "Reconfiguration was successful" appears, press **Close** and **Add** again. The window closes by itself; nothing is installed yet.
2. Open **Kol Shabbat** at the top of the store and press **Install**. The setup opens right away, no restart needed.
3. **When**: see this week's candle-lighting time and a line confirming the Gemini voice was found. Pick how long before candle lighting to announce (15–120 minutes, default 60).
4. **Where**: speakers are pre-selected. TVs and bedrooms are left out and named on the screen. Add phones if you like.
5. **Volume**: one slider per speaker, default 40%. After the announcement every speaker goes back to its previous volume.
6. Home Assistant's own **Name and assign** dialog needs no area: press **Skip and finish**.

Every step, with screenshots: [full install guide in Hebrew](https://homemindil.github.io/kol-shabbat/). In older HACS you add the repository under ⋮ → Custom repositories (type *Integration*) and restart after the download.

### Which speakers work

Kol Shabbat needs a player that can play an audio file. The setup screen offers only those and names the ones that are not supported.

| Player | What happens |
|---|---|
| Sonos, Google Nest/Home, HomePod and most other speakers in Home Assistant | Supported and pre-selected |
| Speakers in bedrooms and kids' rooms | Offered, not pre-selected |
| TVs and streaming boxes | Not offered. Google Cast TVs are offered but not pre-selected |
| Alexa (Echo) speakers and amplifiers that cannot play a file | Not supported, named on the screen. Choose a phone notification instead |

### Entities

| Entity | Meaning |
|---|---|
| Next announcement | Weekday and time, e.g. "Friday 15:17"; attributes list the next six Shabbatot |
| This week | Portion or festival name; the full text is in the `text` attribute |
| Candle lighting | Weekday and time, e.g. "Friday 16:17" |
| Havdalah | Weekday and time, e.g. "Saturday 17:16" |
| Voice (diagnostic) | Ready / Waiting to be prepared / Daily quota used up / Error / Gemini not found |
| Weekly announcements | On/off switch |
| Play now | Plays this week's announcement immediately |

The time sensors also carry the exact ISO time in a `timestamp` attribute, for automations.

### Free voice quota

The free Gemini key allows about ten text-to-speech readings a day. Kol Shabbat creates the audio **once a week** (noon on the day before candle lighting) and keeps it in the Home Assistant TTS cache, so the Friday announcement and every further *Play now* reuse the same file. Only the first generation each week uses a reading.

If the quota is used up (HTTP 429), a notification explains that it renews daily around midnight Pacific time (10:00 in Israel), that phones still got the text, and that Friday's announcement will retry by itself. The *Voice* sensor shows *Daily quota used up*.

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
