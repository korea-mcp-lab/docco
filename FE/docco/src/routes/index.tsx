import LandingPage from "../pages/LandingPage";
import TeamsPage from "../pages/TeamsPage";
import DoccoPage from "../pages/DoccoPage";
import ProfilePage from "../pages/ProfilePage";
import TeamSettingsPage from "../pages/TeamSettingsPage";

export const routes = [
    {
        path: "/",
        element: <LandingPage />,
    },
    {
        path: "/teams",
        element: <TeamsPage />,
    },          
    {
        path: "/docco/:teamId",
        element: <DoccoPage />,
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