import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import UpsellSuggestions from './components/FrontDesk/UpsellSuggestions';
import RecommendationDashboard from './components/Concierge/RecommendationDashboard';
import ScriptSupport from './components/CallCenter/ScriptSupport';
import ServiceManagement from './components/Admin/ServiceManagement';
import GuestProfiles from './components/Guests/GuestProfiles';
import Layout from './components/Shared/Layout';

function App() {
  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<UpsellSuggestions />} />
          <Route path="/front-desk" element={<UpsellSuggestions />} />
          <Route path="/concierge" element={<RecommendationDashboard />} />
          <Route path="/call-center" element={<ScriptSupport />} />
          <Route path="/admin" element={<ServiceManagement />} />
          <Route path="/guests" element={<GuestProfiles />} />
        </Routes>
      </Layout>
    </Router>
  );
}

export default App;

