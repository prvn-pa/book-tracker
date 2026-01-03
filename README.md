# Book Tracker - Simple PyQt App for track your reading

### Screenshots

![](./img/img.png)

Book tracker is a simple python app to track your reading progress. You can add a book (manually) at particular date. All the data will be saved locally. For sync function, you need to create a separate github repo with finegrained access token.

## Installation (in Linux)

- download/clone this repository
- extract and copy the BookTracker directory to the some local directory
- change the `PATH` name in both `launcher.sh` and `.desktop` files
- copy the `.desktop` to `.local/share/applications` (in Gnome)

## Sync

- for sync already you should have github account
- create a separate repo for data sync and create finegrained access tokens for that directory (with read/write access)
- fill the columns in sync tab of the app
- if success it should show the last synced details and options for manual sync and reauthorization

## Note

- code generation is assisted by commercial LLMs like Gemini, ChatGPT and Perplexity
- icon image is retrived from `flaticon.com`