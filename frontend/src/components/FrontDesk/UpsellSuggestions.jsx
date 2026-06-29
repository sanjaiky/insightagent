import { useState } from 'react';
import { getRecommendations, getService, searchServices } from '../../api/client';
import ServiceCard from './ServiceCard';
import './UpsellSuggestions.css';

const UpsellSuggestions = () => {
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [selectedService, setSelectedService] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleSearch = async (query) => {
    if (query.length < 2) {
      setSearchResults([]);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const results = await searchServices(query);
      setSearchResults(results);
    } catch (err) {
      setError('Failed to search services');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleServiceSelect = async (serviceId) => {
    setSelectedService(serviceId);
    setLoading(true);
    setError(null);
    setRecommendations([]);

    try {
      // Get service details
      const service = await getService(serviceId);
      
      // Get recommendations
      const recs = await getRecommendations(serviceId, null, 5);
      setRecommendations(recs.recommendations);
    } catch (err) {
      setError('Failed to load recommendations');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="upsell-suggestions">
      <div className="header">
        <h1>Front Desk Upsell Suggestions</h1>
        <p>Search for a service to see upsell recommendations for guests</p>
      </div>

      <div className="search-section">
        <input
          type="text"
          placeholder="Search services (e.g., 'Spa', 'Pool', 'Dining')..."
          value={searchQuery}
          onChange={(e) => {
            setSearchQuery(e.target.value);
            handleSearch(e.target.value);
          }}
          className="search-input"
        />
      </div>

      {error && <div className="error-message">{error}</div>}

      {loading && <div className="loading">Loading...</div>}

      {searchResults.length > 0 && (
        <div className="search-results">
          <h3>Select a Service:</h3>
          <div className="service-grid">
            {searchResults.map((service) => (
              <div
                key={service.id}
                className={`service-item ${selectedService === service.id ? 'selected' : ''}`}
                onClick={() => handleServiceSelect(service.id)}
              >
                <h4>{service.name}</h4>
                {service.category && <p className="category">{service.category}</p>}
                {service.price !== null && service.price !== undefined && (
                  <p className="price">${service.price}</p>
                )}
                {service.duration_minutes && (
                  <p className="duration">{service.duration_minutes} min</p>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {recommendations.length > 0 && (
        <div className="recommendations-section">
          <h2>💡 Upsell Suggestions</h2>
          <p className="subtitle">Services frequently booked together:</p>
          <div className="recommendations-grid">
            {recommendations.map((rec) => (
              <ServiceCard key={rec.id} service={rec} />
            ))}
          </div>
        </div>
      )}

      {searchQuery.length >= 2 && searchResults.length === 0 && !loading && (
        <div className="no-results">
          <p>No services found matching "{searchQuery}"</p>
        </div>
      )}
    </div>
  );
};

export default UpsellSuggestions;

