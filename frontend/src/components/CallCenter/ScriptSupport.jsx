import { useState } from 'react';
import { searchServices, getRecommendations, getService } from '../../api/client';
import ScriptCard from './ScriptCard';
import './ScriptSupport.css';

const ScriptSupport = () => {
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedService, setSelectedService] = useState(null);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleServiceSelect = async (serviceId) => {
    setSelectedService(null);
    setLoading(true);
    setError(null);
    setRecommendations([]);

    try {
      const [service, recs] = await Promise.all([
        getService(serviceId),
        getRecommendations(serviceId, null, 3)
      ]);

      setSelectedService(service);
      setRecommendations(recs.recommendations);
    } catch (err) {
      setError('Failed to load service data');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = async (query) => {
    if (query.length < 2) {
      setError(null);
      return;
    }
    
    setLoading(true);
    setError(null);
    try {
      const results = await searchServices(query, 5);
      if (results.length > 0) {
        handleServiceSelect(results[0].id);
      } else {
        setError(`No services found matching "${query}"`);
      }
    } catch (err) {
      setError('Search failed. Please try again.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const generateScript = (service, recommendations) => {
    if (!service) return '';

    let script = `╔═══════════════════════════════════════════════════════╗\n`;
    script += `║           CALL CENTER SCRIPT - SERVICE DETAILS          ║\n`;
    script += `╚═══════════════════════════════════════════════════════╝\n\n`;
    
    script += `📋 SERVICE INFORMATION\n`;
    script += `━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n`;
    script += `Service Name: ${service.name}\n\n`;
    
    if (service.description) {
      script += `Description:\n${service.description}\n\n`;
    }
    
    script += `Details:\n`;
    if (service.category) {
      script += `  • Category: ${service.category}\n`;
    }
    if (service.service_type) {
      script += `  • Type: ${service.service_type}\n`;
    }
    if (service.location) {
      script += `  • Location: ${service.location}\n`;
    }
    if (service.price !== null && service.price !== undefined) {
      script += `  • Price: $${service.price}\n`;
    }
    if (service.duration_minutes) {
      script += `  • Duration: ${service.duration_minutes} minutes\n`;
    }
    if (service.availability_hours) {
      script += `  • Available: ${service.availability_hours}\n`;
    }
    if (service.capacity) {
      script += `  • Capacity: ${service.capacity} guests\n`;
    }

    if (recommendations.length > 0) {
      script += `\n\n💡 UPSELL OPPORTUNITIES\n`;
      script += `━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n`;
      script += `Based on booking patterns, guests often also book:\n\n`;
      
      recommendations.forEach((rec, idx) => {
        script += `${idx + 1}. ${rec.name}`;
        if (rec.price !== null && rec.price !== undefined) {
          script += ` ($${rec.price})`;
        }
        script += `\n`;
        if (rec.description) {
          script += `   "${rec.description.substring(0, 120)}${rec.description.length > 120 ? '...' : ''}"\n`;
        }
        if (rec.location) {
          script += `   📍 ${rec.location}\n`;
        }
        script += `\n`;
      });
      
      script += `\n💬 SUGGESTED PHRASES:\n`;
      script += `━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n`;
      script += `"Many of our guests also enjoy [Service Name]..."\n`;
      script += `"Would you be interested in adding [Service Name] to your stay?"\n`;
      script += `"I can also arrange [Service Name] for you..."\n`;
    }

    script += `\n╔═══════════════════════════════════════════════════════╗\n`;
    script += `║                    END OF SCRIPT                      ║\n`;
    script += `╚═══════════════════════════════════════════════════════╝\n`;
    
    return script;
  };

  return (
    <div className="script-support">
      <div className="header">
        <h1>Call Center Script Support</h1>
        <p>Generate talking points and upsell suggestions for customer calls</p>
      </div>

      <div className="search-section">
        <div className="search-container">
          <input
            type="text"
            placeholder="Search service to generate script (e.g., 'Spa', 'Pool', 'Dining')..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyPress={(e) => {
              if (e.key === 'Enter') {
                handleSearch(searchQuery);
              }
            }}
            className="search-input"
          />
          <button 
            onClick={() => handleSearch(searchQuery)} 
            className="search-button"
            disabled={loading || searchQuery.length < 2}
          >
            {loading ? 'Loading...' : 'Generate Script'}
          </button>
        </div>
      </div>

      {error && <div className="error-message">{error}</div>}

      {loading && <div className="loading">Loading service information...</div>}

      {selectedService && (
        <div className="script-section">
          <div className="script-display">
            <div className="script-header">
              <h2>Generated Script</h2>
              <button 
                onClick={() => {
                  const script = generateScript(selectedService, recommendations);
                  navigator.clipboard.writeText(script);
                  alert('Script copied to clipboard!');
                }}
                className="copy-button"
              >
                📋 Copy Script
              </button>
            </div>
            <pre className="script-content">{generateScript(selectedService, recommendations)}</pre>
          </div>

          {recommendations.length > 0 && (
            <div className="recommendations-section">
              <h3>Upsell Opportunities</h3>
              <p className="section-subtitle">Services frequently booked together:</p>
              <div className="recommendations-list">
                {recommendations.map((rec) => (
                  <ScriptCard key={rec.id} recommendation={rec} />
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {!selectedService && !loading && (
        <div className="placeholder">
          <div className="placeholder-icon">📞</div>
          <p>Enter a service name above to generate a call script</p>
        </div>
      )}
    </div>
  );
};

export default ScriptSupport;

