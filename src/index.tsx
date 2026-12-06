import {
  ButtonItem,
  Dropdown,
  DropdownItem,
  Field,
  PanelSection,
  PanelSectionRow,
  SliderField,
  TextField,
  ToggleField,
  staticClasses,
} from "@decky/ui";
import { addEventListener, callable, definePlugin, removeEventListener } from "@decky/api";
import { useEffect, useState } from "react";
import { FaGlasses } from "react-icons/fa";

type Settings = {
  brightness?: number;
  dimmer?: string;
  spatial_mode?: string;
  stabilizer?: boolean;
};
type State = Settings & { connected: boolean; version?: string; id?: string; error?: string };
type Profile = { name: string; settings: Settings; builtin: boolean };
type Result = { ok: boolean; error?: string };
type ApplyResult = {
  applied: string[];
  failed: { setting: string; error: string } | null;
  error?: string;
};

const getState = callable<[], State>("get_state");
const setters = {
  brightness: callable<[number], Result>("set_brightness"),
  dimmer: callable<[string], Result>("set_dimmer"),
  spatial_mode: callable<[string], Result>("set_spatial_mode"),
  stabilizer: callable<[boolean], Result>("set_stabilizer"),
};
const listProfiles = callable<[], { profiles: Profile[]; error?: string }>("list_profiles");
const applyProfile = callable<[string], ApplyResult>("apply_profile");
const saveCurrentProfile = callable<[string, boolean], Result>("save_current_profile");
const deleteProfile = callable<[string], Result>("delete_profile");

const DIMMER = ["clear", "shade", "theatre"];
const SPATIAL = [
  ["anchor", "Anchor"],
  ["follow", "Follow"],
  ["side_view", "Side View"],
  ["ultrawide", "UltraWide"],
];

// The QAM remounts the panel when a dropdown menu closes, so the picks live outside the component.
const kept: { selected?: string; lastApplied?: string } = {};

function Content() {
  const [state, setState] = useState<State>({ connected: false });
  const [error, setError] = useState<string>();
  const [profiles, setProfiles] = useState<Profile[]>([]);
  const [selected, keepSelected] = useState(kept.selected);
  const [lastApplied, keepLastApplied] = useState(kept.lastApplied);
  const setSelected = (name?: string) => keepSelected((kept.selected = name));
  const setLastApplied = (name: string) => keepLastApplied((kept.lastApplied = name));
  const [newName, setNewName] = useState("");
  const [busy, setBusy] = useState(false);

  const refresh = async () => {
    setBusy(true);
    const [s, p] = await Promise.all([getState(), listProfiles()]);
    setState(s);
    setError(s.error ?? p.error);
    setProfiles(p.profiles);
    setBusy(false);
  };

  useEffect(() => {
    void refresh();
    const onConnection = (connected: boolean) => {
      if (!connected) setState({ connected: false });
    };
    addEventListener<[boolean]>("connection", onConnection);
    return () => removeEventListener("connection", onConnection);
  }, []);

  // Replugged glasses show up without a tap: retry 3 s after each failed attempt while the panel is open.
  useEffect(() => {
    if (state.connected || busy) return;
    const t = setTimeout(() => void refresh(), 3000);
    return () => clearTimeout(t);
  }, [state.connected, busy]);

  // The value shows as applied only once the glasses accept it; otherwise the previous value stays.
  const set = async <K extends keyof typeof setters>(
    key: K,
    value: Parameters<(typeof setters)[K]>[0],
  ) => {
    const r = await (setters[key] as (v: typeof value) => Promise<Result>)(value);
    if (r.ok) setState((s) => ({ ...s, [key]: value }));
    // The glasses switch spatial mode to Follow when the stabilizer changes: show what they report.
    if (r.ok && key === "stabilizer") setState(await getState());
    setError(r.ok ? undefined : `${key.replace("_", " ")}: ${r.error}`);
  };

  const apply = async (name: string) => {
    const r = await applyProfile(name);
    if (r.error) setError(r.error);
    else if (r.failed)
      setError(`${name}: ${r.failed.setting.replace("_", " ")} failed, ${r.failed.error}`);
    else setLastApplied(name);
    const s = await getState();
    setState(s);
    if (!r.error && !r.failed) setError(s.error);
  };

  const save = async () => {
    const r = await saveCurrentProfile(target, !newName.trim());
    setError(r.error);
    if (r.ok) {
      setProfiles((await listProfiles()).profiles);
      setSelected(target);
      setNewName("");
    }
  };

  const remove = async (name: string) => {
    const r = await deleteProfile(name);
    setError(r.error);
    if (r.ok) {
      setSelected(undefined);
      setProfiles((await listProfiles()).profiles);
    }
  };

  const off = !state.connected;
  const profile = profiles.find((p) => p.name === selected);
  // An empty name saves over the selected user profile.
  const target = newName.trim() || (profile && !profile.builtin ? profile.name : "");

  return (
    <>
      <PanelSection title="Glasses">
        <PanelSectionRow>
          <Field label={state.connected ? "Connected" : "Not connected"}>
            {state.connected ? `${state.version ?? ""} ${state.id ?? ""}` : ""}
          </Field>
        </PanelSectionRow>
        {error && (
          <PanelSectionRow>
            <Field label="Error" description={error} />
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <SliderField
            label="Brightness"
            value={state.brightness ?? 0}
            min={0}
            max={9}
            step={1}
            showValue
            disabled={off}
            onChange={(v) => void set("brightness", v)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <SliderField
            label="Dimmer"
            value={Math.max(0, DIMMER.indexOf(state.dimmer ?? ""))}
            min={0}
            max={DIMMER.length - 1}
            step={1}
            notchCount={DIMMER.length}
            notchLabels={DIMMER.map((label, notchIndex) => ({ notchIndex, label }))}
            notchTicksVisible
            disabled={off}
            onChange={(i) => void set("dimmer", DIMMER[i])}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <DropdownItem
            label="Spatial mode"
            rgOptions={SPATIAL.map(([data, label]) => ({ data, label }))}
            selectedOption={state.spatial_mode}
            disabled={off}
            onChange={(o) => void set("spatial_mode", o.data as string)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label="Stabilizer"
            checked={state.stabilizer ?? false}
            disabled={off}
            onChange={(v) => void set("stabilizer", v)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={busy} onClick={() => void refresh()}>
            {busy ? "Connecting…" : "Reconnect / refresh"}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
      <PanelSection title="Profiles">
        {lastApplied && (
          <PanelSectionRow>
            <Field label="Last applied">{lastApplied}</Field>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <Dropdown
            rgOptions={profiles.map((p) => ({
              data: p.name,
              label: p.builtin ? `${p.name} (built-in)` : p.name,
            }))}
            selectedOption={selected}
            strDefaultLabel="Choose a profile"
            onChange={(o) => setSelected(o.data as string)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={off || !profile}
            onClick={() => profile && void apply(profile.name)}
          >
            Apply
          </ButtonItem>
        </PanelSectionRow>
        {profile && !profile.builtin && (
          <PanelSectionRow>
            <ButtonItem layout="below" onClick={() => void remove(profile.name)}>
              Delete "{profile.name}"
            </ButtonItem>
          </PanelSectionRow>
        )}
        <PanelSectionRow>
          <TextField
            label="New profile name"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem layout="below" disabled={off || !target} onClick={() => void save()}>
            {newName.trim() || !target ? "Save as new profile" : `Save to "${target}"`}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
}

export default definePlugin(() => ({
  name: "XREAL Deck",
  titleView: <div className={staticClasses.Title}>XREAL Deck</div>,
  content: <Content />,
  icon: <FaGlasses />,
}));
