import { createContext, useContext } from "react";

export interface Playing {
  url: string;
  at?: number | null;
}

export const PlayContext = createContext<(video: Playing) => void>(() => undefined);

/** Plays a video in the app's player (see VideoPlayerProvider). */
export const usePlayVideo = () => useContext(PlayContext);
