# Sync across devices

An optional, free sign-in that keeps progress the same on every device:

- **The Covenant reader:** bookmarks, where you last stopped, and reading plans.
- **Ruth in Hebrew:** lessons, words and their review schedule, points, streak and tests.

Everything still saves on the device first, so both apps work offline and for
anyone who never signs in. Theme (light or dark) and reading order stay
per device.

## How it's built

- `sync.js` (repo root) does all of it, for both apps. `firebase-config.js`
  holds the Firebase web settings; while it says `null`, no sign-in shows.
- Sign-in is email and password through Firebase Authentication. Google's
  sign-in pop-up and emailed sign-in links don't work reliably inside an
  iPhone Home Screen app (the link opens Safari, not the app), so email and
  password is the one way that works everywhere.
- Each person's progress is one Firestore document, `users/{their id}`.
  `firestore.rules` lets only that person read or write it.
- It uses Firebase's plain web addresses, not the Firebase library, so
  nothing extra downloads for people who don't sign in.
- Where to find it: the reader's Bookmarks panel and Reading plan panel
  ("Sign in to sync across your devices"), and Ruth in Hebrew's menu
  ("Sync across devices"). No new space is taken on screen.

How two devices are settled is described at the top of `sync.js`.

## Setting up the Firebase project (free Spark plan)

1. Open console.firebase.google.com, sign in with a Google account and tap
   **Create a project**. Name it (for example *The Covenant*). Google
   Analytics isn't needed.
2. **Build > Authentication > Get started > Sign-in method > Email/Password.**
   Turn on the first switch only (leave *Email link* off) and **Save**.
3. **Build > Firestore Database > Create database.** Pick a location near
   you, choose **production mode**, and create it.
4. In Firestore, open **Rules**, replace everything with `firestore.rules`
   from this folder, and **Publish**.
5. **Project settings** (the gear) **> General > Your apps > Web (`</>`)**.
   Give it a nickname, leave Hosting unticked, **Register app**, and copy the
   `firebaseConfig` values into `firebase-config.js`.

The web config values aren't secret: Firebase puts them in every page that
uses it. The rules are what keep each person's data private.

## Testing

`firebase.json` here runs the Auth and Firestore emulators with these rules
(`firebase emulators:start --only auth,firestore --project demo-covenant`).
`sync.js` talks to them when `firebase-config.js` includes
`emulator: { auth: 'http://127.0.0.1:9099', firestore: 'http://127.0.0.1:8080' }`.
