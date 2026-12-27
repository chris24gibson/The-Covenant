/* The Covenant · sync settings (Firebase)
 *
 * Signing in is optional. Set this to null to hide the sign-in everywhere;
 * the reader and Ruth in Hebrew then save everything on the device only.
 *
 * The values below are the web app's config, pasted from the Firebase console
 * (Project settings > General > Your apps). These values are not secret:
 * Firebase puts them in every web page that uses it. What keeps each
 * person's data private is the Firestore rules in claude/sync/firestore.rules.
 * Only apiKey and projectId are used.
 */
window.COVENANT_FIREBASE = {
  apiKey: 'AIzaSyCywwXHSEGB1GwCpcvBjxxdo9CzE_83Cys',
  authDomain: 'the-covenant-6da60.firebaseapp.com',
  projectId: 'the-covenant-6da60',
  storageBucket: 'the-covenant-6da60.firebasestorage.app',
  messagingSenderId: '845435234009',
  appId: '1:845435234009:web:ad5796597ac7cbfa1e40c8'
};
