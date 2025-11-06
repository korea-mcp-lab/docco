import { useEffect } from "react"
import { RouterProvider, createBrowserRouter } from "react-router-dom"
import { routes } from "./routes"
import { useAuthStore } from "./store/useAuthStore"
import { getToken } from "./api/auth"

const router = createBrowserRouter(routes)

function App() {
  const fetchUser = useAuthStore((state) => state.fetchUser)

  // 토큰이 있으면 사용자 정보 가져오기
  useEffect(() => {
    const token = getToken()
    if (token) {
      fetchUser()
    }
  }, [fetchUser])

  return <RouterProvider router={router} />
}

export default App
