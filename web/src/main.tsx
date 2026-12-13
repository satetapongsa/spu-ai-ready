import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";

/** The skill check joined the quiz; old links (and ?program=) still land on it. */
function SkillsMoved() {
  return <Navigate to={`/quiz${useLocation().search}`} replace />;
}
import "./styles.css";
import Layout from "./components/Layout";
import { SessionProvider } from "./session";
import Home from "./pages/Home";
import Programs from "./pages/Programs";
import ProgramDetail from "./pages/ProgramDetail";
import Faculty from "./pages/Faculty";
import Admissions from "./pages/Admissions";
import InfoPage from "./pages/InfoPage";
import Search from "./pages/Search";
import Quiz from "./pages/Quiz";
import QuizResult from "./pages/QuizResult";
import Apply from "./pages/Apply";
import Chat from "./pages/Chat";
import Connect from "./pages/Connect";
import { Login, Register } from "./pages/Auth";
import { ForgotPassword, ResetPassword, VerifyEmail } from "./pages/Account";
import Admin from "./pages/Admin";
import Me from "./pages/Me";
import Confirm from "./pages/Confirm";
import NotFound from "./pages/NotFound";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <SessionProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Home />} />
            <Route path="programs" element={<Programs />} />
            <Route path="programs/:slug" element={<ProgramDetail />} />
            <Route path="faculties/:slug" element={<Faculty />} />
            <Route path="admissions" element={<Admissions />} />
            <Route path="pages/:slug" element={<InfoPage />} />
            <Route path="search" element={<Search />} />
            <Route path="recommend" element={<Navigate to="/quiz" replace />} />
            <Route path="quiz" element={<Quiz />} />
            <Route path="quiz/result/:id" element={<QuizResult />} />
            <Route path="skills" element={<SkillsMoved />} />
            <Route path="apply" element={<Apply />} />
            <Route path="chat" element={<Chat />} />
            <Route path="connect" element={<Connect />} />
            <Route path="login" element={<Login />} />
            <Route path="register" element={<Register />} />
            <Route path="me" element={<Me />} />
            <Route path="forgot-password" element={<ForgotPassword />} />
            <Route path="reset-password" element={<ResetPassword />} />
            <Route path="verify-email" element={<VerifyEmail />} />
            <Route path="admin" element={<Admin />} />
            <Route path="exec" element={<Navigate to="/admin?tab=overview" replace />} />
            <Route path="exec/applications" element={<Navigate to="/admin?tab=applications" replace />} />
            <Route path="applications/confirm/:token" element={<Confirm />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </SessionProvider>
  </StrictMode>,
);
