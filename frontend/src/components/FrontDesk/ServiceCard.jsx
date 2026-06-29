import './ServiceCard.css';

const ServiceCard = ({ service }) => {
  const formatScore = (score) => {
    return (score * 100).toFixed(0);
  };

  return (
    <div className="service-card">
      <div className="service-header">
        <h3>{service.name}</h3>
        {service.score && (
          <span className="score-badge">{formatScore(service.score)}% match</span>
        )}
      </div>
      
      {service.description && (
        <p className="description">{service.description}</p>
      )}
      
      <div className="service-details">
        {service.category && (
          <span className="detail-tag category">{service.category}</span>
        )}
        {service.service_type && (
          <span className="detail-tag type">{service.service_type}</span>
        )}
        {service.location && (
          <span className="detail-tag location">📍 {service.location}</span>
        )}
      </div>
      
      <div className="service-footer">
        {service.price !== null && service.price !== undefined && (
          <div className="price">${service.price}</div>
        )}
        {service.duration_minutes && (
          <div className="duration">⏱️ {service.duration_minutes} min</div>
        )}
        {service.availability_hours && (
          <div className="availability">🕐 {service.availability_hours}</div>
        )}
      </div>
    </div>
  );
};

export default ServiceCard;

