import { useState, useEffect } from 'react';
import { listServices, getRecommendations } from '../../api/client';
import RecommendationCard from './RecommendationCard';
import './RecommendationDashboard.css';

const RecommendationDashboard = () => {
  const [services, setServices] = useState([]);
  const [selectedService, setSelectedService] = useState(null);
  const [recommendations, setRecommendations] = useState(null);
  const [method, setMethod] = useState(null);
  const [loading, setLoading] = useState(false);
  const [categoryFilter, setCategoryFilter] = useState('all');

  useEffect(() => {
    loadServices();
  }, [categoryFilter]);

  const loadServices = async () => {
    setLoading(true);
    try {
      const params = categoryFilter !== 'all' ? { category: categoryFilter } : {};
      const data = await listServices(params.category, null, 100);
      setServices(data);
    } catch (err) {
      console.error('Failed to load services:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleServiceSelect = async (serviceId) => {
    setSelectedService(serviceId);
    setLoading(true);
    setRecommendations(null);
    setMethod(null);

    try {
      const data = await getRecommendations(serviceId, null, 10);
      setRecommendations(data.recommendations);
      setMethod(data.method_used);
    } catch (err) {
      console.error('Failed to load recommendations:', err);
    } finally {
      setLoading(false);
    }
  };

  const categories = ['all', ...new Set(services.map(s => s.category).filter(Boolean))];

  return (
    <div className="recommendation-dashboard">
      <div className="header">
        <h1>Concierge Recommendation Dashboard</h1>
        <p>Browse services and view AI-powered recommendations</p>
      </div>

      <div className="filters">
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="category-filter"
        >
          {categories.map(cat => (
            <option key={cat} value={cat}>
              {cat === 'all' ? 'All Categories' : cat}
            </option>
          ))}
        </select>
        <div className="service-count">
          {services.length} service{services.length !== 1 ? 's' : ''} available
        </div>
      </div>

      <div className="dashboard-content">
        <div className="services-panel">
          <h2>Available Services</h2>
          {loading && <div className="loading">Loading...</div>}
          <div className="services-list">
            {services.map((service) => (
              <div
                key={service.id}
                className={`service-item ${selectedService === service.id ? 'selected' : ''}`}
                onClick={() => handleServiceSelect(service.id)}
              >
                <h3>{service.name}</h3>
                <p className="meta">
                  {service.category && <span>{service.category}</span>}
                  {service.category && service.service_type && <span> • </span>}
                  {service.service_type && <span>{service.service_type}</span>}
                  {service.price !== null && service.price !== undefined && (
                    <>
                      <span> • </span>
                      <span className="price">${service.price}</span>
                    </>
                  )}
                </p>
                {service.description && (
                  <p className="description">{service.description.substring(0, 100)}...</p>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="recommendations-panel">
          {selectedService && (
            <>
              <h2>Recommendations</h2>
              {method && (
                <div className="method-badge">
                  Method: {method === 'content_based' ? 'Content-Based' : 'Co-Occurrence'}
                </div>
              )}
              {loading && <div className="loading">Loading recommendations...</div>}
              {recommendations && (
                <div className="recommendations-list">
                  {recommendations.length > 0 ? (
                    recommendations.map((rec) => (
                      <RecommendationCard key={rec.id} recommendation={rec} />
                    ))
                  ) : (
                    <div className="no-recommendations">
                      <p>No recommendations available for this service.</p>
                    </div>
                  )}
                </div>
              )}
            </>
          )}
          {!selectedService && (
            <div className="placeholder">
              <div className="placeholder-icon">👈</div>
              <p>Select a service to view recommendations</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default RecommendationDashboard;

