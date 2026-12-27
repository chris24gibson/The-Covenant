/* The Covenant · sync settings (Firebase)
 *
 * Signing in is optional. While this is null, the reader and Ruth in Hebrew
 * show no sign-in at all and save everything on the device, as before.
 *
 * To turn sync on, paste the web app's config from the Firebase console
 * (Project settings > General > Your apps). These values are not secret:
 * Firebase puts them in every web page that uses it. What keeps each
 * person's data private is the Firestore rules in claude/sync/firestore.rules.
 * Only apiKey and projectId are used.
 */
window.COVENANT_FIREBASE = null;
