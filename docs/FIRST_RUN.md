# Your first real batch, start to finish

About 30 minutes the first time. After that it is steps 5 and 6.

0. **Easiest start:** double-click `Start on Mac.command` or `Start on Windows.bat` (Linux: `./start.sh`). It does steps 1 and 3 for you.
1. **Check the computer.** `python scripts/doctor.py`. Fix anything marked FIX. It tells you the exact command.
2. **Open the app.** `python scripts/app.py --open`. The strip at the top shows three ticks: settings found, accounts chosen, first run reviewed.
3. **Turn on sending, once.** In "Where posts go", use the **Connect your social planner** card: paste your Private Integration key and your Location ID, then press "Test and save". The key is checked first and kept on this computer only, never in this folder. [docs/CONNECT.md](CONNECT.md) shows where to get both, step by step.
   - Other way: set `HIGHLEVEL_TOKEN`, `HIGHLEVEL_LOCATION_ID` and `HIGHLEVEL_USER_ID` in your environment before you start the app. Never put them in a file in this folder.
   - Either way, `python scripts/doctor.py` should now say OK for all three and where each one comes from.
4. **Choose where posts go.** The app looks up your accounts right after you connect. Pick one account for each platform, or "Do not post here", then press "Save where posts go". "Find my connected accounts" looks them up again.
5. **Make the posts.** Drop in one video of you talking. Leave the options alone the first time. Leave **Quick preview first** ticked: a 4-minute video gives you a rough, half-size preview in roughly 5 to 15 minutes. Open Review, check that the clips and the words are right, fix what is not and press "Save my changes". Then press **Make the final version** on the run. The full-quality version takes roughly 15 to 40 minutes depending on the computer, and it keeps the clips, words and dates from the preview. From the command line the same thing is `python scripts/run.py video.mp4 --preview`, then the same command without `--preview`.
6. **Review, approve, send.** Open Review. Watch every short with sound. Fix words and dates. Press "Approve and save". Back in the app, press "Check what will be sent", then "Save as drafts". Look at the drafts in your social planner. When you trust it, use "Schedule posts" instead.

## A week later

Download each platform's results file and add it under "Add results for this run". After about 20 posts the app starts choosing the look, style and posting hour that have worked best for you.

## What it never does on its own

- Post or schedule anything you have not approved
- Change words you said, except names in your word list
- Use client images you have not cleared
