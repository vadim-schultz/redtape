import { cleanup, screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { renderWithProviders } from "../../../test/renderWithProviders";
import DocumentDetailPage from "./DocumentDetailPage";

// The source is read once, when its module loads, so the variable is set before any import.
vi.hoisted(() => {
  vi.stubEnv("VITE_DOCUMENTS_SOURCE", "resolved");
});

beforeEach(() => window.localStorage.setItem("locale", "en"));
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const flags = {
  has_category: true,
  has_edges: true,
  has_screenshot: true,
  has_snapshot: true,
};

/** A registry document as `GET /api/v1/documents/:id` sends it; `item` is set by each test. */
const baseDetail = {
  id: "doc-1",
  slug: "doc-1-slug",
  title: "Residency Registration",
  description: "Register your residence within two weeks.",
  official_url: null,
  jurisdiction_id: "de-by-m",
  jurisdiction_path: [],
  categories: [],
  flags,
  rating: 0.6,
  confidence: 0.7,
  mention_count: 2,
  description_source: null,
  text_locale: "en",
  representative_candidate_id: null,
  group: null,
  aliases: [],
  requirements: [],
  ingress: [],
  egress: [],
  members: [],
  members_truncated: false,
  sources: [],
  screenshots: [],
};

const registrationEvidence = {
  text: "Vorlage für die Anmeldung.",
  condition: null,
  level: "DE",
  service_title: "Anmeldung",
  source_url: "https://service.example.test/anmeldung",
  form_url: "https://form.example.test/anmeldung.pdf",
};

const stateEvidence = {
  text: "Bei einem Umzug innerhalb Bayerns.",
  condition: "Umzug innerhalb Bayerns",
  level: "09",
  service_title: "Ummeldung",
  source_url: "https://service.example.test/bayern",
  form_url: null,
};

const birthCertificateLine = {
  title: "Geburtsurkunde beantragen",
  item_id: "item-3",
  entry_kind: "requirement",
  levels: ["DE"],
  service_count: 1,
  evidence: [
    {
      text: "Antrag auf Geburtsurkunde.",
      condition: null,
      level: "DE",
      service_title: "Geburtsurkunde",
      source_url: "https://service.example.test/geburt",
      form_url: null,
    },
  ],
};

/** An item page with a linked need, a plain need with two levels, one use and two services. */
const itemPage = {
  kind: "document",
  needs: [
    {
      title: "Meldebescheinigung",
      item_id: "item-2",
      entry_kind: "requirement",
      levels: ["DE", "09"],
      service_count: 2,
      evidence: [registrationEvidence, stateEvidence],
    },
  ],
  used_for: [birthCertificateLine],
  used_for_total: 1,
  services: [
    {
      title: "Anmeldung",
      level: "DE",
      source_url: "https://service.example.test/anmeldung",
    },
    { title: "Ummeldung", level: "09", source_url: null },
  ],
};

/** A need whose only evidence has no source link and whose line has no item. */
const unlinkedNeedPage = {
  kind: "task",
  needs: [
    {
      title: "Passfoto",
      item_id: null,
      entry_kind: "form",
      levels: ["DE"],
      service_count: 1,
      evidence: [
        {
          text: "Biometrisches Passfoto.",
          condition: null,
          level: "DE",
          service_title: "Ausweis",
          source_url: null,
          form_url: null,
        },
      ],
    },
  ],
  used_for: [],
  used_for_total: 0,
  services: [],
};

/** A use list that holds every used-for line on the page: one line, total one. */
const completeUsePage = {
  kind: "document",
  needs: [],
  used_for: [birthCertificateLine],
  used_for_total: 1,
  services: [],
};

/** A line of the used-for list, numbered so a test can find it by its title. */
function usedForLine(number: number) {
  return {
    title: `Use ${number}`,
    item_id: null,
    entry_kind: "requirement",
    levels: ["DE"],
    service_count: 1,
    evidence: [
      {
        text: `Text ${number}`,
        condition: null,
        level: "DE",
        service_title: "Service",
        source_url: null,
        form_url: null,
      },
    ],
  };
}

/** One window of the used-for lines of a list that holds `total` lines. */
function usedForWindow(total: number, url: URL) {
  const offset = Number(url.searchParams.get("offset"));
  const limit = Number(url.searchParams.get("limit"));
  const count = Math.max(0, Math.min(limit, total - offset));
  const lines = Array.from({ length: count }, (_, index) =>
    usedForLine(offset + index + 1),
  );
  return { lines, total };
}

function renderDetail() {
  return renderWithProviders(
    <Routes>
      <Route path="/documents/:id" element={<DocumentDetailPage />} />
    </Routes>,
    { initialEntries: ["/documents/doc-1"] },
  );
}

type Handler = (url: URL) => unknown;

/** Serve each path from its handler; every other request answers 404. */
function stubRoutes(routes: Record<string, Handler>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = new URL(String(input));
    const handler = routes[url.pathname];
    if (handler === undefined) return new Response("", { status: 404 });
    return new Response(JSON.stringify(handler(url)), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** Serve ``detail`` as the document; the used-for route serves ``usedFor``. */
function stubDetail(detail: unknown, totalUses = 0) {
  return stubRoutes({
    "/api/v1/documents/doc-1": () => detail,
    "/api/v1/documents/doc-1/used-for": (url) =>
      usedForWindow(totalUses, url),
  });
}

it("shows needs, uses and services with a level and a source link on each line", async () => {
  stubDetail({ ...baseDetail, item: itemPage }, 1);
  const { user } = renderDetail();

  expect(await screen.findByText("What you need")).toBeVisible();
  expect(screen.getByText("What it is used for")).toBeVisible();
  expect(screen.getByText("Vorlage für die Anmeldung.")).toHaveAttribute(
    "lang",
    "de",
  );
  expect(
    screen.getByText("Bei einem Umzug innerhalb Bayerns."),
  ).toHaveAttribute("lang", "de");
  expect(screen.getAllByText("Bayern").length).toBeGreaterThan(0);
  expect(screen.getAllByText("Federal").length).toBeGreaterThan(0);
  expect(screen.getByText("2 services")).toBeInTheDocument();
  expect(
    screen.getByRole("link", { name: "Meldebescheinigung" }),
  ).toHaveAttribute("href", "/documents/item-2");
  expect(screen.getByRole("link", { name: "Form" })).toHaveAttribute(
    "href",
    "https://form.example.test/anmeldung.pdf",
  );

  await user.click(screen.getByRole("button", { name: "Services behind it" }));
  expect(await screen.findByText("Ummeldung")).toBeVisible();
  // Two needs and one use have a source; of the services, only Anmeldung has one.
  expect(screen.getAllByRole("link", { name: "Source" })).toHaveLength(4);
});

it("shows no item sections for a document without an item", async () => {
  stubDetail({ ...baseDetail, item: itemPage }, 1);
  renderDetail();
  expect(await screen.findByText("What you need")).toBeVisible();
  cleanup();

  stubDetail({ ...baseDetail, item: null });
  renderDetail();
  expect(await screen.findByText("Residency Registration")).toBeVisible();
  expect(screen.queryByText("What you need")).toBeNull();
  expect(screen.queryByText("What it is used for")).toBeNull();
  expect(
    screen.queryByRole("button", { name: "Services behind it" }),
  ).toBeNull();
});

it("shows no link for a line without a source_url", async () => {
  stubDetail({ ...baseDetail, item: unlinkedNeedPage });
  renderDetail();

  expect(
    await screen.findByText("Biometrisches Passfoto."),
  ).toHaveAttribute("lang", "de");
  expect(screen.queryByRole("link", { name: "Source" })).toBeNull();
});

it("loads used-for lines page by page up to a total above 150", async () => {
  const fetchMock = stubDetail(
    {
      ...baseDetail,
      item: {
        ...itemPage,
        needs: [],
        services: [],
        used_for: Array.from({ length: 50 }, (_, index) =>
          usedForLine(index + 1),
        ),
        used_for_total: 160,
      },
    },
    160,
  );
  const { user } = renderDetail();

  expect(await screen.findByText("Use 50")).toBeInTheDocument();
  expect(screen.queryByText("Use 51")).toBeNull();
  await user.click(
    await screen.findByRole("button", { name: "Show all 160" }),
  );
  expect(await screen.findByText("Use 150")).toBeInTheDocument();
  expect(screen.queryByText("Use 151")).toBeNull();
  await user.click(screen.getByRole("button", { name: "Show all 160" }));
  expect(await screen.findByText("Use 160")).toBeInTheDocument();
  expect(
    screen.queryByRole("button", { name: /Show all/ }),
  ).toBeNull();

  const windows = fetchMock.mock.calls
    .map(([input]) => new URL(String(input)))
    .filter((url) => url.pathname.endsWith("/used-for"))
    .map((url) => `${url.searchParams.get("offset")}+${url.searchParams.get("limit")}`);
  expect(windows).toEqual(["50+100", "150+100"]);
});

it("shows no \"show all\" button when the page holds every used-for line", async () => {
  stubDetail({ ...baseDetail, item: completeUsePage }, 1);
  renderDetail();

  expect(await screen.findByText("Geburtsurkunde beantragen")).toBeVisible();
  expect(
    screen.queryByRole("button", { name: /Show all/ }),
  ).toBeNull();
});
