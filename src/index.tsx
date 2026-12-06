import { PanelSection, PanelSectionRow, staticClasses } from "@decky/ui";
import { definePlugin } from "@decky/api";
import { FaGlasses } from "react-icons/fa";

function Content() {
  return (
    <PanelSection title="Glasses">
      <PanelSectionRow>Skeleton</PanelSectionRow>
    </PanelSection>
  );
}

export default definePlugin(() => ({
  name: "XREAL Deck",
  titleView: <div className={staticClasses.Title}>XREAL Deck</div>,
  content: <Content />,
  icon: <FaGlasses />,
}));
