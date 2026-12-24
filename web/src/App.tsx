import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router";
import { Layout } from "@/components/Layout";
import { Loading } from "@/components/states";
import { TryIt } from "@/screens/TryIt";

// The first load is the public Try it page; the others load on demand.
const MyStudies = lazy(() => import("@/screens/MyStudies").then((m) => ({ default: m.MyStudies })));
const Research = lazy(() => import("@/screens/Research").then((m) => ({ default: m.Research })));
const Scorecard = lazy(() => import("@/screens/Scorecard").then((m) => ({ default: m.Scorecard })));
const TrackRecord = lazy(() => import("@/screens/TrackRecord").then((m) => ({ default: m.TrackRecord })));

export function App() {
  return (
    <Suspense fallback={<Loading what="the page" />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<TryIt />} />
          <Route path="research" element={<Research />} />
          <Route path="scorecard" element={<Scorecard />} />
          <Route path="my-studies/:id?" element={<MyStudies />} />
          <Route path="track-record" element={<TrackRecord />} />
          {/* the old site's address */}
          <Route path="research-lab" element={<Navigate to="/research" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
