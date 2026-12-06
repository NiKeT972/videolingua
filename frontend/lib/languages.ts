/** Display names in each language's own script, for the picker. */
export const NATIVE: Record<string, string> = {
  en: "English",
  hi: "हिन्दी",
  mr: "मराठी",
  bn: "বাংলা",
  gu: "ગુજરાતી",
  kn: "ಕನ್ನಡ",
  ml: "മലയാളം",
  ta: "தமிழ்",
  te: "తెలుగు",
  pa: "ਪੰਜਾਬੀ",
  od: "ଓଡ଼ିଆ",
  fr: "Français",
  es: "Español",
  de: "Deutsch",
  ja: "日本語",
};

export const VOICE_LABELS: Record<string, string> = {
  auto: "Best available",
  edge: "Microsoft neural voice",
  sarvam: "Sarvam Bulbul",
  xtts: "Clone the original speaker",
};

export const STAGE_HELP: Record<string, string> = {
  extract: "Pulling the speech track out of the video",
  transcribe: "Writing down what is said, with timestamps",
  translate: "Translating each line with the lines before it as context",
  qa: "Checking for missing numbers, wrong script and untranslated lines",
  voice: "Recording every translated line",
  assemble: "Fitting each line into the time the speaker used",
  mux: "Putting the new audio and subtitles into the video",
  lipsync: "Re-animating the mouth to match the new audio",
};
