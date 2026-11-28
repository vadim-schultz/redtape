import type { ComponentType } from "react";
import { FaProjectDiagram } from "react-icons/fa";
import type { IconType } from "react-icons";

import MenuIconLink from "../../../components/ui/MenuIconLink";
import { useLocale } from "../../../contexts/LocaleContext";
import { isDiscoveryAdminUnavailable } from "../utils/discoveryAdminProbeErrors";
import DiscoveryAdminMenuUnavailable from "./DiscoveryAdminMenuUnavailable";
import { useDiscoveryAdminProbe } from "../hooks/useDiscoveryAdminProbe";

type LocalizedLabel = Record<string, string> & { en: string };

const DISCOVERY_MENU_LINKS: ReadonlyArray<{
  Icon: IconType;
  label: LocalizedLabel;
  to: string;
}> = [
  {
    Icon: FaProjectDiagram,
    label: { de: "Ablauf", en: "Flow" },
    to: "/admin/discovery/flow",
  },
];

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
    <>
      {DISCOVERY_MENU_LINKS.map(({ Icon, label, to }) => (
        <MenuIconLink
          Icon={Icon}
          key={to}
          label={label[locale] ?? label.en}
          to={to}
        />
      ))}
    </>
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
