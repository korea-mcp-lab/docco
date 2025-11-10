import LandingPage from "../pages/LandingPage";
import TeamsPage from "../pages/TeamsPage";
import DoccoPage from "../pages/DoccoPage";
import ProfilePage from "../pages/ProfilePage";
import TeamSettingsPage from "../pages/TeamSettingsPage";
import DocumentDetailPage from "../pages/DocumentDetailPage";
import AuthCallbackPage from "../pages/AuthCallbackPage";
import TeamJoinPage from "../pages/TeamJoinPage";

export const routes = [
    {
        path: "/",
        element: <LandingPage />,
    },
    {
        path: "/auth/callback",
        element: <AuthCallbackPage />,
    },
    {
        path: "/teams",
        element: <TeamsPage />,
    },
    {
        path: "/teams/join/:inviteCode",
        element: <TeamJoinPage />,
    },
    {
        path: "/docco/:teamId",
        element: <DoccoPage />,
    },
    {
        path: "/docco/:teamId/:documentType/:documentId",
        element: <DocumentDetailPage />,
    },
    {
        path: "/profile",
        element: <ProfilePage />,
    },
    {
        path: "/team-settings/:teamId",
        element: <TeamSettingsPage />,
    }
];