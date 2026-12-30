# Connect your social planner (HighLevel)

This is a one-time setup, about five minutes. After it, the app can save drafts and schedule posts in your HighLevel Social Planner.

**In short:** make a Private Integration key in your sub-account, paste it into the app with your Location ID, press **Test and save**.

- [What you need](#what-you-need)
- [Step 1: make the key](#step-1-make-the-key)
- [Step 2: find your Location ID](#step-2-find-your-location-id)
- [Step 3: connect in the app](#step-3-connect-in-the-app)
- [No app? Use the terminal](#no-app-use-the-terminal)
- [What is stored where](#what-is-stored-where)
- [Rotate or remove the key](#rotate-or-remove-the-key)
- [When something goes wrong](#when-something-goes-wrong)

## What you need

- Admin access to the HighLevel **sub-account** you post from. Make the key inside the sub-account, not at the agency level.
- The social accounts (Instagram, Facebook and so on) already connected in that sub-account's Social Planner.

## Step 1: make the key

1. Open the sub-account in HighLevel.
2. Go to **Settings**, then **Private Integrations**. If you do not see it, turn it on under **Labs** first.
3. Click **Create new Integration**. Name it something you will recognise, like `Video Engine`.
4. Tick these permissions. Names can differ slightly: tick the ones that match.

   - [ ] View and edit social planner posts: `socialplanner/post.readonly`, `socialplanner/post.write`
   - [ ] View social planner accounts: `socialplanner/account.readonly`
   - [ ] View and upload media: `medias.readonly`, `medias.write`
   - [ ] View users: `users.readonly`
   - [ ] View locations: `locations.readonly`

5. Click **Create**. HighLevel shows the key **once**. Copy it now.

Do not paste the key into a chat, an email or a file in this project.

## Step 2: find your Location ID

Open your sub-account in the browser and look at the address:

```
https://app.gohighlevel.com/v2/location/AbC123xyz456/dashboard
```

The Location ID is the part after `/location/`. Here it is `AbC123xyz456`. If your agency uses its own web address, the part after `/location/` is still the one you want. You can paste the whole address into the app and it takes the right part.

## Step 3: connect in the app

1. Start the app: `python scripts/app.py --open`
2. Scroll to **Where posts go**. The **Connect your social planner** card is at the top. The first tick at the top of the page links to it too.
3. Paste the key into **Private Integration key** and the ID into **Location ID**.
4. Press **Test and save**.

What happens next:

- The app asks HighLevel for your location with that key. **Nothing is saved unless the key works.**
- If your team has one person, posts go out as that person. If it has more, pick one under **Posts go out as** and press save.
- The app then looks up your connected accounts. Pick one for each platform and press **Save where posts go**.

The card now reads something like: **Connected to Acme Roofing · key ending 1a2b · stored in your system keychain**.

## No app? Use the terminal

```
python scripts/connection.py set      # asks for the key (hidden as you type), the Location ID and the user ID
python scripts/connection.py status   # shows which values are set and where each comes from. Never the key.
python scripts/connection.py forget   # removes the saved connection
python scripts/doctor.py              # the three sending lines say OK and where each value comes from
```

`set` saves without checking the key. Run `python scripts/social_drafts.py accounts` to see that it works.

**The environment way still works and always wins.** Set `HIGHLEVEL_TOKEN`, `HIGHLEVEL_LOCATION_ID` and `HIGHLEVEL_USER_ID` in the environment you start the app from. If any of the three is set there, the card in the app only reports and cannot be changed. To use the card instead, remove them and start the app again.

## What is stored where

| What | Where | Secret? |
| --- | --- | --- |
| The key | Your system keychain, if the optional `keyring` package is installed (`pip install keyring`) and works. Otherwise the private file below. | Yes |
| Location ID, location name, user ID, user name | The private file below | No |
| Which account each platform posts to | `social.accounts.json` in the project folder (git-ignored) | No |

The private file is `connection.json` in a folder **outside** this project:

- Windows: `%APPDATA%\lead-venture-video-engine\`
- macOS: `~/Library/Application Support/lead-venture-video-engine/`
- Linux: `$XDG_CONFIG_HOME/lead-venture-video-engine/` or `~/.config/lead-venture-video-engine/`

On macOS and Linux the file can be read only by you (mode 600, folder 700). On Windows it sits in your own user profile. `python scripts/connection.py status` prints the exact path.

What the app never does with the key: write it inside the project folder, send it back to the page, show it, or put it in a log. The page only ever sees the last 4 characters. If a tool's output happens to contain the key, it is replaced with `[hidden]` before it is shown.

Two optional settings: `LVVE_CONFIG_DIR` puts the private file in another folder (never inside the project), and `LVVE_NO_KEYRING=1` keeps the key in the file even when a keychain is there.

## Rotate or remove the key

**Rotate (swap for a new key):**

1. In HighLevel: **Settings**, **Private Integrations**, open your integration, then **Rotate and expire this token later**. Copy the new key.
2. In the app: press **Disconnect**, paste the new key and the Location ID, press **Test and save**.
3. Your account choices are kept. Check **Posts go out as** again.

**If the key may have leaked:** in HighLevel choose **Expire Now** (or delete the integration), then make a new one and connect again.

**Remove it from this computer:** press **Disconnect** in the app, or run `python scripts/connection.py forget`. This removes the key from the keychain and deletes the private file. It does not change anything in HighLevel. To switch the key off everywhere, delete the integration in HighLevel.

## When something goes wrong

| The app says | What it means | What to do |
| --- | --- | --- |
| That key was not accepted. | HighLevel did not recognise the key (401). | Copy the whole key again. If you lost it, rotate it and use the new one. |
| That key cannot see this location: check the Location ID and that the key has the permissions listed. | The key is real but may not open this location (403). | Check the Location ID. Make sure the key was made inside this sub-account and has **View locations** ticked. |
| That location was not found. | No location has that ID (404). | Copy the part after `/location/` again. |
| That Location ID does not look right. | The ID has the wrong shape (400 or 422), or has spaces or symbols. | Copy the part after `/location/` again. |
| Paste the whole Private Integration key. | The key was cut short or has a space in it. | Copy it again in one piece. |
| The key works, but it cannot list your team. | The key has no **View users** permission. | Edit the integration, tick `users.readonly`, then press **Load my team**. Or paste the user ID by hand. |
| Too many tries in a short time. | HighLevel is limiting requests (429). | Wait a minute, then try again. |
| Your social planner could not be reached. | No internet, or HighLevel is down. | Check the connection and try again. |
| Your social planner had a problem (500). | HighLevel had an error. | Try again in a minute. |
| The connection on this computer is set in the environment... | One of the three values is set as an environment variable. | Change it there, or remove all three and use the card. |
| No connected accounts were found. | The key works, but the Social Planner has no accounts. | Connect your social accounts in HighLevel, then press **Find my connected accounts**. |
| A draft or upload is refused later (401 or 403) | A permission is missing. | Edit the integration and tick every box in Step 1, then try again. |

Nothing is ever saved when a check fails, so it is safe to try again.

**A note on the user ID.** You only need it by hand when the team cannot be listed. In HighLevel it is usually under **Settings**, **My Staff**: open the person and copy the ID at the end of the address.

## More than one brand (clients)

Each brand has its own connection, because each client is its own sub-account with its own key and Location ID.

1. In the app, open **Brands** and press **Add a brand** (name, main color, logo, handle, website, word list).
2. Open **Where posts go**, pick that brand in the **Brand** list at the top, then do Steps 1 to 3 above with that client's key and Location ID.
3. Press **Find my connected accounts** and pick that brand's accounts.

What keeps clients apart:

- **A run keeps its brand.** The brand you pick when you start a run is saved in the run's folder (`work/brand.json`). It is made in that look, and carrying it on later goes back to the same brand.
- **A run is sent through its own brand.** Sending uses the connection and accounts of the run's brand, whichever brand is active at that moment.
- **Sending stops instead of guessing.** If the run's brand has no connection or no accounts, or the connection in use belongs to another brand, nothing is sent and the message names the brand.
- **Results are kept apart.** Each brand's numbers are in its own folder (`learn/` for the first brand, `learn/brands/ID/` for the others), so one client's results never set another client's defaults.

What you saved before you had a second brand (the connection, `social.accounts.json`, the results in `learn/`) belongs to the brand that was active at that time. Nothing has to be moved.

The three environment variables still win, and they apply to every brand. Use them only on a computer that posts for one business.

In the terminal, add `--brand ID` (see `python scripts/white_label.py --list` for the IDs):

```
python scripts/connection.py set --brand acme-roofing
python scripts/connection.py status --brand acme-roofing
python scripts/social_drafts.py accounts --brand acme-roofing --save instagram="acmeroofing"
python scripts/run.py footage.mp4 --brand acme-roofing
```

## Optional: YouTube numbers without an export file

The app can read the public views, likes and comments of your recent videos and match them to the posts made here (**What is working**, **Get my YouTube numbers**). It needs a free YouTube Data API key. The key only reads public numbers. It cannot post, and it does not sign in to your channel.

How long people watched (retention, watch %) is not public, so it does not come this way. Keep adding that with the export file under a run.

**Make the key (about 3 minutes):**

1. Open the Google Cloud console (console.cloud.google.com) and sign in. Any Google account works: it does not have to be the one that owns the channel.
2. Create a project (the name does not matter).
3. Open **APIs and Services**, then **Library**. Search for **YouTube Data API v3**, open it and press **Enable**.
4. Open **APIs and Services**, then **Credentials**. Press **Create credentials**, then **API key**. Copy the key.
5. Restrict it: open the key, and under **API restrictions** choose **Restrict key** and tick only **YouTube Data API v3**. Leave **Application restrictions** on **None** (the app runs on your computer, not on a website). Save.

**Use it:** in the app, under **What is working**, pick the brand, type the channel handle (like `@yourname`), paste the key and press **Get my YouTube numbers**. The key is kept only when it works, in the same place as the planner key (your system keychain, or the private file outside this folder), and it is never shown again. The channel is remembered for each brand. One key works for every brand.

In the terminal:

```
python scripts/connection.py youtube                       # type the key (hidden)
python scripts/results_youtube.py --channel @yourhandle     # fetch, match, add the numbers
python scripts/results_youtube.py --channel @yourhandle --dry-run   # show what matches, add nothing
```

`YOUTUBE_API_KEY` in the environment wins over the saved key.

It costs three requests for up to 50 videos, out of the 10,000 a day a key normally gets for free. Answers are kept for an hour (`out/cache/youtube`), so asking again within the hour costs nothing.

| What you see | What it means | What to do |
|---|---|---|
| That YouTube key was not accepted. | The key was copied wrong or deleted. | Copy the whole key again. |
| YouTube Data API v3 is not turned on for this key. | Step 3 was skipped. | Enable the API in the Library, then try again. |
| This key is restricted in a way that blocks this computer. | The key has a website or IP restriction. | Set Application restrictions to None. |
| The YouTube key has used up its requests for today. | The daily limit was reached. | Try again after midnight Pacific time. |
| No YouTube channel was found for @name. | The handle is misspelled. | Copy the handle from your channel page. |
| No posts matched yet. | No video's title or description starts like a post made here. | Posts are recorded when a run is sent. Videos uploaded by hand match only if the title or description opens with the same words. |

Numbers are only ever what YouTube returned. Likes that are hidden, or comments that are turned off, come back with no number and are recorded as 0, the same as an export file without that column.
