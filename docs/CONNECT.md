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
