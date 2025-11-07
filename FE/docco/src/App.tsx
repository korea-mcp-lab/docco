import { useEffect } from "react"
import { RouterProvider, createBrowserRouter } from "react-router-dom"
import { routes } from "./routes"
import { useAuthStore } from "./store/useAuthStore"
import { getToken } from "./api/auth"

const router = createBrowserRouter(routes)

function App() {
  const fetchUser = useAuthStore((state) => state.fetchUser)
  const setInitialized = useAuthStore((state) => state.setInitialized)

  // 앱 초기 로드 시 pendingInviteCode를 sessionStorage에 백업
  useEffect(() => {
    const pendingCode = localStorage.getItem('pendingInviteCode');
    if (pendingCode) {
      sessionStorage.setItem('pendingInviteCode', pendingCode);
      const time = localStorage.getItem('pendingInviteCodeTime');
      if (time) {
        sessionStorage.setItem('pendingInviteCodeTime', time);
      }
    }
  }, []);

  // 토큰이 있으면 사용자 정보 가져오기, 없으면 초기화 완료 상태로 설정
  useEffect(() => {
    const token = getToken()
    if (token) {
      fetchUser()
    } else {
      setInitialized()
    }
  }, [fetchUser, setInitialized])

  return <RouterProvider router={router} />
}

export default App
