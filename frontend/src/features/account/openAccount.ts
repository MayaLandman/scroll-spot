import { createContext, useContext } from "react";

/** Opens the account sheet the app shell owns, so any page can offer sign-in. */
export const OpenAccountContext = createContext<() => void>(() => undefined);
export const useOpenAccount = () => useContext(OpenAccountContext);
