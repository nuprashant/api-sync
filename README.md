# Comment sync

This tool copies comments from your source system into a Google Sheet. It also asks Claude, an AI service made by Anthropic, to label some of them.

**This version was built for the [DummyJSON](https://dummyjson.com) demo comments API and expects its data layout.** To use another source, a developer needs to adapt the code first. See [Using another source](#using-another-source).

## What it does

Each run:

1. Fetches the comments from your source system.
2. Sends the text of the first 20 comments to Claude, which labels each one.
3. Writes all the comments to the **Comments** tab of your Google Sheet.

| Column | What it holds |
| --- | --- |
| `id` | The comment's ID in the source system |
| `body` | The comment text |
| `likes` | Number of likes |
| `username` | Who wrote it |
| `sentiment` | Claude's label: positive, neutral or negative |
| `topic` | Claude's short description of the subject |
| `needs_reply` | TRUE if Claude thinks the comment needs an answer |
| `review` | Empty, unless Claude could not label the comment. Then it gives the reason. |

### Know this before you run it

- **Comment text is sent to Claude.** The text of every comment being labelled goes to Anthropic over the internet, and Anthropic charges your account for it. The `username`, `id` and `likes` columns are not sent, but a name written inside a comment is.
- **Each run replaces the Comments tab's contents.** Anything you typed or changed in the columns above is lost. Keep your own notes in a different tab.
- **Only the first 20 comments are labelled**, in the order the source system sends them. The rest are still copied, with the label columns left empty. To change the number, see [Run it](#run-it).

## Install on a Mac

You need:

- access to the project's page on GitHub
- the web address and key for your source system, or the [demo settings](#try-it-with-the-demo), which need no account
- a Google account
- a Claude API key from the [Claude Console](https://platform.claude.com), on an account with credit

Replace anything written like `YOUR_THIS` with your own value. To run a command, paste it into the **Terminal** app and press Return.

### Step 1: Install uv

uv is the free program that runs this tool. Paste this, then close Terminal and open it again:

```
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Step 2: Get the project

1. On the project's GitHub page, click **Code**, then **Download ZIP**.
2. Open your Downloads folder. If you see a ZIP file and not a folder, double-click it to unzip it.
3. Rename the unzipped folder from `api-sync-main` to `api-sync`.
4. Move it into your home folder: in Finder, choose **Go > Home** and drag it there. Do not keep it in Downloads, Desktop or Documents, where macOS can block scheduled runs.

Then run:

```
cd ~/api-sync
uv sync
```

This downloads everything the tool needs, including Python.

### Step 3: Give the tool access to your Google Sheet

The tool signs in to Google with its own "service account", a kind of robot user.

1. In the [Google Cloud Console](https://console.cloud.google.com), create a project and turn on the **Google Sheets API**.
2. Create a **service account**. Open it, go to **Keys**, and add a new key of type **JSON**. A file downloads.
3. Move that file somewhere permanent outside the project folder, and note where it is.
4. Copy the service account's email address and share your Google Sheet with it as an **Editor**.
5. Make sure the sheet has a tab named exactly `Comments`.

### Step 4: Enter your settings

This opens a settings file called `.env` in TextEdit:

```
cd ~/api-sync
touch .env
open -e .env
```

Add these four lines with your own values, then save. To try the tool with demo comments, use the [demo settings](#try-it-with-the-demo) for the first two:

```
SOURCE_URL=YOUR_SOURCE_WEB_ADDRESS
SOURCE_API_KEY=YOUR_SOURCE_KEY
GOOGLE_SA_KEY_PATH=/Users/YOUR_MAC_USERNAME/YOUR_KEY_FILE.json
SHEET_ID=YOUR_SHEET_ID
```

The sheet ID is the long code in your sheet's web address, between `/d/` and `/edit`.

### Step 5: Enter your Claude key

The Claude key goes in a separate file. The folder name below is fixed, so type it as shown:

```
mkdir -p ~/.config/clickahead
touch ~/.config/clickahead/anthropic.env
open -e ~/.config/clickahead/anthropic.env
```

Add this line with your own key, then save:

```
ANTHROPIC_API_KEY=YOUR_CLAUDE_KEY
```

Keep both settings files and the Google key file private. Anyone who has them can use your accounts.

## Try it with the demo

DummyJSON is a free public service with made-up comments. Follow the install steps, but in Step 4 use these for the first two lines of `.env`:

```
SOURCE_URL=https://dummyjson.com/comments?limit=30
SOURCE_API_KEY=demo
```

The key can be any text, but it cannot be blank. Do not use a real key, because whatever you enter is sent to DummyJSON.

Then follow [Run it](#run-it). You should see `Wrote 30 rows to Comments`. A demo run also replaces the Comments tab's contents, and sends the first 20 comments to Claude, which Anthropic charges for. To try it without using Claude, add `--classify 0`.

## Run it

```
cd ~/api-sync
uv run sync.py
```

When it works, you see a line like `Wrote 30 rows to Comments`.

To label a different number of comments, add `--classify` and the number. This labels the first 50:

```
uv run sync.py --classify 50
```

Use `--classify 0` to label none. No comment text is then sent to Claude, and the label columns are left empty. The number applies to that run only; the next run goes back to 20 unless you add it again.

## Using another source

The tool expects the source to send its comments in this layout, with these exact names:

```
{
  "comments": [
    {
      "id": 1,
      "body": "The comment text",
      "likes": 3,
      "user": { "username": "someone" }
    }
  ]
}
```

Extra details are ignored. The tool sends the key in a header called `X-API-Key` and copies only the comments in the first reply, so a source that works differently also needs code changes.

If the layout is different, changing `SOURCE_URL` is not enough. The run usually stops with a message like one of these:

- `Sync failed: KeyError: 'comments'`: the tool could not find the name in quotes. It may be another name, such as `'likes'` or `'user'`.
- `Sync failed: TypeError: list indices must be integers or slices, not str`: the source sent a plain list, without the outer `comments` part.

When you see one of these, nothing was sent to Claude and the sheet was not changed. Ask a developer to adapt `map_record` and `main` in `sync.py`.

## Schedule it

This runs the tool every day at 8:00 in the morning, using the Mac's built-in scheduler, cron. Paste it once:

```
(crontab -l 2>/dev/null; echo "0 8 * * * cd ~/api-sync && $(which uv) run sync.py >> cron.log 2>&1") | crontab -
```

If macOS asks whether Terminal may make changes, allow it.

- **Different time:** before pasting, change `0 8`, which is the minute and then the hour on a 24-hour clock. For 17:30, use `30 17`.
- **Different number of comments:** before pasting, add `--classify` and the number after `sync.py`.
- **See what is scheduled:** `crontab -l`
- **Stop it:** `crontab -l | grep -v "sync.py" | crontab -`. To change a schedule, stop it first, then paste the new one.

The Mac must be on and awake at that time, or that run is skipped. Each scheduled run also replaces the tab's contents and sends comment text to Claude.

To check on scheduled runs, open `cron.log` in the project folder for the result of each one, or `sync.log` for the details with dates and times.

## Error messages

The **Where** column says where a message appears:

- **Screen:** in Terminal, or in `cron.log` for scheduled runs. All of these except the two `--classify` messages start with `Sync failed:`, and the details are also in `sync.log`.
- **Sheet:** in the `review` column, after `needs_review:`. The run continued, and only that comment was not labelled.
- **Log:** only in `sync.log`.

`…` and `N` stand for details that vary.

| Message | Where | What it means | What to do |
| --- | --- | --- | --- |
| `argument --classify: must be 0 or more` | Screen | You gave a negative number. | Use 0 or a higher whole number. |
| `argument --classify: invalid count value: '…'` | Screen | What you typed after `--classify` is not a whole number. | Use digits only, such as `--classify 50`. |
| `ConfigError: Missing settings in .env: …` | Screen | The settings it names are missing or blank. | Add them to `.env` (Step 4) and save. |
| `AuthError: Source API returned N. Check SOURCE_API_KEY.` | Screen | Your source system refused the key. | Check `SOURCE_API_KEY` in `.env`. If it is correct, ask the source system's provider for a new key. |
| `NotFound: Source API returned 404 for …` | Screen | There is nothing at the source web address. | Check `SOURCE_URL` in `.env` for typing mistakes. |
| `RateLimited: Source API still returned 429 after N retries` | Screen | The source system says it is getting too many requests. The tool waited and retried, without success. | Wait a while and run it again. If it keeps happening, schedule it less often or ask the provider about limits. |
| `ServerError: Source API still returned N after N retries` | Screen | The source system has a fault. The tool retried, without success. | Run it again later. If it continues, contact the source system's provider. |
| `TabNotFound: No tab named 'Comments' in spreadsheet '…'. Its tabs are: …. Check SHEET_ID and the tab name. A SHEET_ID already set in the terminal overrides the one in .env.` | Screen | The tool opened the spreadsheet it names, but there is no `Comments` tab in it. | If it is the right spreadsheet, name a tab exactly `Comments`. If not, correct `SHEET_ID` in `.env`. If `.env` is already correct, open a new Terminal window and try again. |
| `ClassifyStopped: ANTHROPIC_API_KEY is not set. Add it to ~/.config/clickahead/anthropic.env.` | Screen | The tool cannot find your Claude key. | Repeat Step 5 and save the file. |
| `ClassifyStopped: Claude API returned 401: … Check ANTHROPIC_API_KEY.` | Screen | Claude refused the key. | Check the key in the Step 5 file, or create a new one in the Claude Console. |
| `ClassifyStopped: Claude API returned N: … Check credit and spend limits in the Claude Console.` | Screen | Your Claude account is out of credit or has reached a spending limit. | Add credit or raise the limit in the Claude Console. |
| `ClassifyStopped: Claude API returned N: … Check the credit balance, key permissions and model name.` | Screen | Claude refused the request for another reason, given in the middle of the message. If it says `no details given`, Claude gave none. | Check your credit and the key's permissions in the Claude Console. If both are fine, send the message to your developer. |
| `KeyError: '…'` or `TypeError: …` | Screen | Most likely, the source's data layout is not the one this tool expects. | See [Using another source](#using-another-source). |
| `Sync failed: …` followed by anything not listed above | Screen | An unexpected problem, described in the words of Google, the source system or your Mac. | Check your internet connection, that the Google key file is where `.env` says, and that the sheet is shared with the service account as an Editor. If it still fails, send `sync.log` to your developer. |
| `Claude API returned N` | Sheet | Claude had a fault or was too busy for this comment. | Run it again later. |
| `could not reach the Claude API (…)` | Sheet | The connection to Claude failed or took too long. | Check your internet connection and run it again. |
| `stop_reason was …` | Sheet | Claude stopped without finishing its answer, twice. | Run it again. If it repeats, read and label the comment yourself. |
| `answer has no text` | Sheet | Claude's answer was empty, twice. | Same as above. |
| `answer is not valid JSON` | Sheet | Claude's answer was not in the format the tool can read, twice. | Same as above. |
| `answer is not a JSON object` | Sheet | Claude's answer had the wrong structure, twice. | Same as above. |
| `answer is missing …` | Sheet | Claude left out the labels it names, twice. | Same as above. |
| `answer has unexpected keys` | Sheet | Claude added extra labels, twice. | Same as above. |
| `sentiment is not positive, neutral or negative` | Sheet | Claude gave a sentiment that is not one of the three allowed, twice. | Same as above. |
| `topic is not a non-empty string` | Sheet | Claude gave no usable topic, twice. | Same as above. |
| `needs_reply is not true or false` | Sheet | Claude gave no clear yes or no on whether a reply is needed, twice. | Same as above. |
| `Got 429, retry N of N in Ns` | Log | The source system asked the tool to slow down, so it is waiting before trying again. | Nothing, unless the run then fails. |
| `Got N, retry N of N in Ns` | Log | The source system had a fault, so the tool is waiting before trying again. | Nothing, unless the run then fails. |
| `Unusable answer N of N from Claude: …` | Log | Claude's answer could not be used. The tool asks up to twice per comment. | Nothing. If both answers fail, the reason appears in the sheet. |
| `Comment … needs review: …` | Log | This comment was not labelled. | Find the comment by its ID in the sheet, then look up the reason in this table. |

If a run fails before it starts writing to the sheet, the sheet keeps what it had from the last run. Every error above that names the source system, Claude, a setting or a missing tab happens before writing.
