import { Link } from "react-router-dom";
import logoImg from "../../assets/logo.png";

const Header = () => {
  return (
    <header className="flex justify-between items-center px-8 py-4 bg-white">
        <div>
            <Link to="/" className="flex items-center gap-2 text-primary text-2xl font-bold">
                <img src={logoImg} alt="Docco Logo" className="w-6 h-6 object-contain" />
                Docco
            </Link>
        </div>
        <Link to="/login" className="bg-primary text-white text-xs px-6 py-2 rounded hover:bg-blue-600 transition-colors">
            LOGIN
        </Link>
    </header>
  );
}

export default Header;
