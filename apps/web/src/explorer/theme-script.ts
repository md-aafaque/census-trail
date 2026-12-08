/** Shared by the server layout and the client theme hook, so it imports nothing from React. */
export const THEME_KEY = "popmap-theme";

/** Runs before the first paint (inline script in the root layout). */
export const THEME_SCRIPT = `try{var t=localStorage.getItem("${THEME_KEY}");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;
