import { Link, useLocation } from 'react-router-dom';
import './Layout.css';

const Layout = ({ children }) => {
  const location = useLocation();

  return (
    <div className="app-layout">
      <nav className="navbar">
        <div className="nav-brand">🏨 Staff Tools</div>
        <div className="nav-links">
          <Link
            to="/front-desk"
            className={location.pathname.includes('front-desk') || location.pathname === '/' ? 'active' : ''}
          >
            Front Desk
          </Link>
          <Link
            to="/concierge"
            className={location.pathname.includes('concierge') ? 'active' : ''}
          >
            Concierge
          </Link>
          <Link
            to="/call-center"
            className={location.pathname.includes('call-center') ? 'active' : ''}
          >
            Call Center
          </Link>
          <Link
            to="/admin"
            className={location.pathname.includes('admin') ? 'active' : ''}
          >
            Admin
          </Link>
          <Link
            to="/guests"
            className={location.pathname.includes('guests') ? 'active' : ''}
          >
            Guest Profiles
          </Link>
        </div>
      </nav>
      <main className="main-content">{children}</main>
    </div>
  );
};

export default Layout;

