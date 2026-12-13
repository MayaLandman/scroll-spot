import { useI18n } from "../i18n/context";
import { CopyButton } from "./CopyButton";

/** Copies the place's summary, ready to paste into the note field of a Google Maps list. */
export function CopyNote({ note, prominent = false }: { note: string; prominent?: boolean }) {
  const { t } = useI18n();
  return <CopyButton text={note} label={t.note.copy} done={t.note.copied} prominent={prominent} />;
}
