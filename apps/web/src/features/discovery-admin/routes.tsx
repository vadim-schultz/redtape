import { Navigate, Route, Routes } from "react-router-dom";

import NotFoundView from "../../components/feedback/NotFoundView";
import DiscoveryAdminLayout from "./components/DiscoveryAdminLayout";
import DiscoveryFlowPage from "./containers/DiscoveryFlowPage";
import RequireDiscoveryAdmin from "./components/RequireDiscoveryAdmin";

/** Routes relative to the ``/admin/discovery/*`` mount. */
export default function DiscoveryAdminRoutes() {
  return (
    <Routes>
      <Route
        element={
          <RequireDiscoveryAdmin>
            <DiscoveryAdminLayout />
          </RequireDiscoveryAdmin>
        }
      >
        <Route index element={<Navigate to="flow" replace />} />
        <Route path="flow" element={<DiscoveryFlowPage />} />
        <Route path="*" element={<NotFoundView />} />
      </Route>
    </Routes>
  );
}
