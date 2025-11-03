import LandingPage from "../pages/LandingPage";
import Dashboard from "../pages/DashboradPage";

export const routes = [
    {
        path: "/",
        element: <LandingPage />,
    },          
    {
        path: "/dashboard",
        element: <Dashboard />,
    }
];