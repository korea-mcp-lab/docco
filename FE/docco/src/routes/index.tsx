import LandingPage from "../pages/LandingPage";
import Main from "../pages/MainPage";
import Profile from "../pages/ProfilePage";

export const routes = [
    {
        path: "/",
        element: <LandingPage />,
    },          
    {
        path: "/main",
        element: <Main />,
    },
    {
        path: "/profile",
        element: <Profile />,
    }
];