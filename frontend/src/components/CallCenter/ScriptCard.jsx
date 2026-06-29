import './ScriptCard.css';

const ScriptCard = ({ recommendation }) => {
  return (
    <div className="script-card">
      <div className="card-header">
        <h4>{recommendation.name}</h4>
        {recommendation.score && (
          <span className="match-badge">
            {(recommendation.score * 100).toFixed(0)}% match
          </span>
        )}
      </div>
      
      {recommendation.description && (
        <p className="description">{recommendation.description}</p>
      )}
      
      <div className="card-info">
        {recommendation.price !== null && recommendation.price !== undefined && (
          <div className="info-item">
            <span className="label">Price:</span>
            <span className="value price">${recommendation.price}</span>
          </div>
        )}
        {recommendation.duration_minutes && (
          <div className="info-item">
            <span className="label">Duration:</span>
            <span className="value">{recommendation.duration_minutes} min</span>
          </div>
        )}
        {recommendation.location && (
          <div className="info-item">
            <span className="label">📍</span>
            <span className="value">{recommendation.location}</span>
          </div>
        )}
      </div>
    </div>
  );
};

export default ScriptCard;

