import { Navigate, Outlet, Route, Routes } from "react-router-dom";

import { hasToken } from "./api";
import { CountPage } from "./pages/CountPage";
import { HistoryDetailPage } from "./pages/HistoryDetailPage";
import { HistoryPage } from "./pages/HistoryPage";
import { LoginPage } from "./pages/LoginPage";

function ProtectedLayout() {
  if (!hasToken()) {
    return <Navigate replace to="/" />;
  }

  return <Outlet />;
}

export function App() {
  return (
    <Routes>
      <Route element={<LoginPage />} path="/" />
      <Route element={<ProtectedLayout />}>
        <Route element={<CountPage />} path="/count" />
        <Route element={<HistoryPage />} path="/history" />
        <Route element={<HistoryDetailPage />} path="/history/:countId" />
      </Route>
      <Route element={<Navigate replace to={hasToken() ? "/count" : "/"} />} path="*" />
    </Routes>
  );
}