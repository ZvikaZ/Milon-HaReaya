# Getting Milon into TestFlight

Do these in order; step 1 takes the longest. The menu names below are Apple's and GitHub's as last known, so a few may be worded slightly differently on screen.

## Step 1: Register the app with Apple

### 1a. Register the bundle ID (the app's permanent id)

1. Go to https://developer.apple.com/account and sign in.
2. Under **Certificates, IDs & Profiles**, click **Identifiers**.
3. Click the blue **+** next to "Identifiers".
4. Choose **App IDs**, then **Continue**. Choose **App**, then **Continue**.
5. Fill in:
   - **Description:** `Milon HaReaya` (English letters only)
   - **Bundle ID:** choose **Explicit** and type `com.haramaty.zvika.milon`. It must match exactly.
   - **Capabilities:** leave everything unticked.
6. Click **Continue**, then **Register**.

### 1b. Create the app in App Store Connect

1. Go to https://appstoreconnect.apple.com and open **Apps**.
2. Click the blue **+**, then **New App**.
3. Fill in:
   - **Platforms:** iOS
   - **Name:** `מילון הראיה`. This is the store name. If Apple says it's taken, try `מילון הראיה - הרב קוק`.
   - **Primary Language:** Hebrew
   - **Bundle ID:** choose `com.haramaty.zvika.milon` from the list. If it isn't there, wait a few minutes after 1a and reload.
   - **SKU:** `milon-hareaya`. This is a private id of your choice that users never see.
   - **User Access:** Full Access
4. Click **Create**.

## Step 2: Add the four secrets to the Milon repo

GitHub never shows a secret again after it's saved, so they can't be copied from ma-roim. Collect the four values again:

| Secret name | Where to find the value |
|---|---|
| `ASC_KEY_P8` | Open the `.p8` file in `C:\Zvika\keys\apple\` in Notepad. Copy **all** of it, including the `-----BEGIN PRIVATE KEY-----` and `-----END PRIVATE KEY-----` lines. |
| `ASC_KEY_ID` | The letters and digits in the file name: `AuthKey_ABCD123456.p8` gives `ABCD123456`. |
| `ASC_ISSUER_ID` | App Store Connect → **Users and Access** → **Integrations** → **App Store Connect API**. It's the long id with dashes above the list of keys, under "Issuer ID". |
| `APPLE_TEAM_ID` | https://developer.apple.com/account → **Membership details** → **Team ID**, 10 characters. |

Then add each one:

1. Go to https://github.com/ZvikaZ/Milon-HaReaya/settings/secrets/actions
2. Click **New repository secret**.
3. **Name:** exactly as in the table, in capitals. **Secret:** the value.
4. Click **Add secret**. Repeat for all four.

Don't paste any of these values into a chat, Claude's included.

## Step 3: The simulator check (no key needed)

1. Go to https://github.com/ZvikaZ/Milon-HaReaya/actions
2. In the left list, click **iPhone build check**.
3. On the right, click **Run workflow**, keep the branch as `master`, and click the green **Run workflow**.
4. Refresh after a few seconds: a run appears. It takes about 20–30 minutes.
5. When it finishes:
   - **Green ✓:** the app built and passed the test on a simulated iPhone. Go to step 4.
   - **Red ✗:** click the run. At the bottom, under **Artifacts**, download **ios-check**. Send Claude the run's link to read the logs and fix it.

## Step 4: Upload to TestFlight

1. In Actions, click **iPhone upload to TestFlight**, then **Run workflow**.
2. **Version:** keep `1.0.0`. Click **Run workflow**. It takes about 15–25 minutes.
3. When it's green, open App Store Connect → **Apps** → **מילון הראיה** → **TestFlight** tab.
4. The build appears as **Processing**, and is usually ready within 15–30 minutes. Apple also emails when it's done.
   - It shouldn't ask about encryption: the app already declares it uses none.

## Step 5: Test on a friend's iPhone (external TestFlight)

### 5a. Test information (once)

In the **TestFlight** tab, click **Test Information** on the left and fill in:

- **Beta App Description:** `מילון מושגים בתורת הרב קוק. בדקו: חיפוש, קריאה, שמירת ערכים, ושהערכים מופיעים בחיפוש של האייפון.`
- **Feedback Email:** your email
- **Contact information** for Apple's reviewer: name, email, phone
- **Sign-in required:** No

### 5b. Create a group and add the build

1. On the left, click the **+** next to **External Testing**. Name the group `חברים` (friends) and click **Create**.
2. In the group, click **+** next to **Builds**, choose the build, and click **Next**.
3. **What to Test:** `הגרסה הראשונה. חפשו ערך, קראו, שמרו ערך, ושתפו ערך. אחר כך משכו למטה במסך הבית של האייפון, וחפשו "אמונה": המילון אמור להופיע.`
4. Click **Submit for Review**. Apple's beta review usually takes about a day, and an email follows.

### 5c. Invite the friend (once the review passes)

1. In the group, under **Testers**, click **+** and add your friend's name and email. Or turn on **Public Link** and send them that link.
2. The friend:
   - installs Apple's free **TestFlight** app from the App Store;
   - opens the email invitation or the link on the iPhone, and taps **Accept**, then **Install**.

### What the friend should check

- **Search and reading:** searching, opening an entry, saving it, and the share sheet all work.
- **iPhone search:** from the home screen, swipe down and type אמונה. The dictionary's entry should appear, and tapping it should open that entry in the app. This is the one thing no test could check before.
- **Offline:** with airplane mode on, the app still opens and still searches.
- **Swipe back:** swiping from the screen's edge goes back. Ask them which edge felt natural.

## What comes later

The store listing needs Hebrew texts, screenshots, a Support page and a Privacy Policy page. The drafts are in `ios/store/` (not in git) for you to read; the pages and screenshots follow once they're approved.
