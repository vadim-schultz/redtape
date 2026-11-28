import type { ComponentType } from "react";
import { FaProjectDiagram } from "react-icons/fa";

import MenuIconLink from "../../../components/ui/MenuIconLink";
import { useLocale } from "../../../contexts/LocaleContext";
import { isDiscoveryAdminUnavailable } from "../utils/discoveryAdminProbeErrors";
import DiscoveryAdminMenuUnavailable from "./DiscoveryAdminMenuUnavailable";
import { useDiscoveryAdminProbe } from "../hooks/useDiscoveryAdminProbe";

type LocalizedLabel = Record<string, string> & { en: string };

const FLOW_LABEL: LocalizedLabel = { de: "Ablauf", en: "Flow" };

type MenuView = "links" | "unavailable" | "hidden";

function menuView(probe: ReturnType<typeof useDiscoveryAdminProbe>): MenuView {
  if (probe.isSuccess) return "links";
  if (probe.isError && isDiscoveryAdminUnavailable(probe.error)) {
    return "unavailable";
  }
  return "hidden";
}

function DiscoveryLinks() {
  const { locale } = useLocale();

  return (
    <MenuIconLink
      Icon={FaProjectDiagram}
      label={FLOW_LABEL[locale] ?? FLOW_LABEL.en}
      to="/admin/discovery/flow"
    />
  );
}

const MENU_VIEWS: Record<MenuView, ComponentType> = {
  links: DiscoveryLinks,
  unavailable: DiscoveryAdminMenuUnavailable,
  hidden: () => null,
};

/** Render discovery navigation, or feedback, for the server admin probe outcome. */
export default function DiscoveryAdminMenuLinks() {
  const View = MENU_VIEWS[menuView(useDiscoveryAdminProbe())];
  return <View />;
}
