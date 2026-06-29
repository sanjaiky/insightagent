import './RecommendationCard.css';

const RecommendationCard = ({ recommendation }) => {
  const formatScore = (score) => {
    return (score * 100).toFixed(0);
  };

  return (
    <div className="recommendation-card">
      <div className="card-header">
        <h3>{recommendation.name}</h3>
        {recommendation.score && (
          <span className="score">{formatScore(recommendation.score)}%</span>
        )}
      </div>
      
      {recommendation.description && (
        <p className="description">{recommendation.description}</p>
      )}
      
      <div className="card-details">
        <div className="detail-row">
          {recommendation.category && (
            <span className="detail-item">
              <span className="label">Category:</span> {recommendation.category}
            </span>
          )}
          {recommendation.service_type && (
            <span className="detail-item">
              <span className="label">Type:</span> {recommendation.service_type}
            </span>
          )}
        </div>
        
        {recommendation.location && (
          <div className="detail-row">
            <span className="detail-item">
              <span className="label">📍 Location:</span> {recommendation.location}
            </span>
          </div>
        )}
      </div>
      
      <div className="card-footer">
        {recommendation.price !== null && recommendation.price !== undefined && (
          <div className="price-info">
            <span className="price-label">Price:</span>
            <span className="price-value">${recommendation.price}</span>
          </div>
        )}
        {recommendation.duration_minutes && (
          <div className="duration-info">
            <span className="duration-label">Duration:</span>
            <span className="duration-value">{recommendation.duration_minutes} min</span>
          </div>
        )}
        {recommendation.availability_hours && (
          <div className="availability-info">
            <span className="availability-label">Available:</span>
            <span className="availability-value">{recommendation.availability_hours}</span>
          </div>
        )}
      </div>
    </div>
  );
};

export default RecommendationCard;

