import { useState, useEffect } from 'react';
import { searchGuests, getGuestProfile } from '../../api/client';
import './GuestProfiles.css';

const GuestProfiles = () => {
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState([]);
  const [selectedGuest, setSelectedGuest] = useState(null);
  const [guestProfile, setGuestProfile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (searchQuery.length >= 1) {
      handleSearch(searchQuery);
    } else {
      setSearchResults([]);
    }
  }, [searchQuery]);

  const handleSearch = async (query) => {
    if (query.length < 1) {
      setSearchResults([]);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const results = await searchGuests(query);
      setSearchResults(results);
    } catch (err) {
      setError('Failed to search guests');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleGuestSelect = async (guestId) => {
    setSelectedGuest(guestId);
    setLoading(true);
    setError(null);
    setGuestProfile(null);

    try {
      const profile = await getGuestProfile(guestId);
      setGuestProfile(profile);
    } catch (err) {
      setError('Failed to load guest profile');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateString) => {
    if (!dateString) return 'N/A';
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', { 
      year: 'numeric', 
      month: 'short', 
      day: 'numeric' 
    });
  };

  const formatCurrency = (amount) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD'
    }).format(amount);
  };

  return (
    <div className="guest-profiles">
      <div className="header">
        <h1>👥 Guest Profiles</h1>
        <p>Search for guests to view their profiles, booking history, and upsell opportunities</p>
      </div>

      <div className="search-section">
        <input
          type="text"
          placeholder="Search by Guest ID..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          className="search-input"
        />
      </div>

      {error && <div className="error-message">{error}</div>}

      {loading && !guestProfile && <div className="loading">Loading...</div>}

      <div className="content-grid">
        {/* Search Results Sidebar */}
        <div className="search-results-panel">
          <h3>Search Results ({searchResults.length})</h3>
          {searchResults.length > 0 ? (
            <div className="guest-list">
              {searchResults.map((guest) => (
                <div
                  key={guest.guest_id}
                  className={`guest-item ${selectedGuest === guest.guest_id ? 'selected' : ''}`}
                  onClick={() => handleGuestSelect(guest.guest_id)}
                >
                  <div className="guest-item-header">
                    <strong>{guest.guest_id}</strong>
                    {guest.persona_type && (
                      <span className="persona-badge">{guest.persona_type}</span>
                    )}
                  </div>
                  <div className="guest-item-details">
                    <span>{guest.total_bookings} bookings</span>
                    <span>•</span>
                    <span>{formatCurrency(guest.total_spent)}</span>
                    {guest.last_booking_date && (
                      <>
                        <span>•</span>
                        <span>Last: {formatDate(guest.last_booking_date)}</span>
                      </>
                    )}
                  </div>
                  {guest.favorite_category && (
                    <div className="guest-item-category">
                      Favorite: {guest.favorite_category}
                    </div>
                  )}
                </div>
              ))}
            </div>
          ) : searchQuery.length >= 1 && !loading ? (
            <div className="no-results">
              <p>No guests found matching "{searchQuery}"</p>
            </div>
          ) : (
            <div className="no-results">
              <p>Start typing to search for guests...</p>
            </div>
          )}
        </div>

        {/* Guest Profile Panel */}
        <div className="profile-panel">
          {guestProfile ? (
            <>
              {/* Guest Header */}
              <div className="profile-header">
                <div>
                  <h2>{guestProfile.guest_id}</h2>
                  <div className="profile-stats">
                    <span className="stat">
                      <strong>{guestProfile.persona.total_bookings}</strong> bookings
                    </span>
                    <span className="stat">
                      <strong>{formatCurrency(guestProfile.persona.total_spent)}</strong> total spent
                    </span>
                    <span className="stat">
                      <strong>{guestProfile.persona.booking_frequency}</strong> visitor
                    </span>
                  </div>
                </div>
                <div className="persona-card">
                  <div className="persona-type">{guestProfile.persona.persona_type}</div>
                  <div className="persona-interests">
                    {guestProfile.persona.interests.map((interest, idx) => (
                      <span key={idx} className="interest-tag">{interest}</span>
                    ))}
                  </div>
                </div>
              </div>

              {/* Persona Details */}
              <div className="persona-section">
                <h3>Guest Persona</h3>
                <div className="persona-grid">
                  <div className="persona-item">
                    <label>Favorite Categories</label>
                    <div className="tags">
                      {guestProfile.persona.favorite_categories.map((cat, idx) => (
                        <span key={idx} className="tag">{cat}</span>
                      ))}
                    </div>
                  </div>
                  <div className="persona-item">
                    <label>Preferred Service Types</label>
                    <div className="tags">
                      {guestProfile.persona.preferred_service_types.map((type, idx) => (
                        <span key={idx} className="tag">{type}</span>
                      ))}
                    </div>
                  </div>
                  <div className="persona-item">
                    <label>Price Preference</label>
                    <span className="tag">{guestProfile.persona.price_range_preference || 'N/A'}</span>
                  </div>
                  <div className="persona-item">
                    <label>Last Booking</label>
                    <span>{formatDate(guestProfile.persona.last_booking_date)}</span>
                  </div>
                </div>
              </div>

              {/* Booking History */}
              <div className="bookings-section">
                <h3>Booking History ({guestProfile.bookings.length})</h3>
                <div className="bookings-table">
                  <table>
                    <thead>
                      <tr>
                        <th>Booking ID</th>
                        <th>Service</th>
                        <th>Category</th>
                        <th>Price</th>
                        <th>Booking Date</th>
                        <th>Service Date</th>
                      </tr>
                    </thead>
                    <tbody>
                      {guestProfile.bookings.map((booking) => (
                        <tr key={booking.id}>
                          <td>{booking.booking_id}</td>
                          <td>
                            <strong>{booking.service_name}</strong>
                          </td>
                          <td>{booking.service_category || '-'}</td>
                          <td>{booking.price ? formatCurrency(booking.price) : '-'}</td>
                          <td>{formatDate(booking.booking_date)}</td>
                          <td>{formatDate(booking.service_date)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* Upsell Opportunities */}
              <div className="upsell-section">
                <h3>💡 Upsell Opportunities ({guestProfile.upsell_opportunities.length})</h3>
                <p className="section-subtitle">
                  Recommended services based on guest preferences and booking history
                </p>
                {guestProfile.upsell_opportunities.length > 0 ? (
                  <div className="upsell-grid">
                    {guestProfile.upsell_opportunities.map((opp) => (
                      <div key={opp.service_id} className="upsell-card">
                        <div className="upsell-header">
                          <h4>{opp.service_name}</h4>
                          <div className="confidence-badge">
                            {Math.round(opp.confidence_score * 100)}% match
                          </div>
                        </div>
                        {opp.service_category && (
                          <div className="upsell-category">{opp.service_category}</div>
                        )}
                        {opp.recommendation_reason && (
                          <p className="recommendation-reason">{opp.recommendation_reason}</p>
                        )}
                        <div className="upsell-details">
                          {opp.price !== null && opp.price !== undefined && (
                            <span className="price">{formatCurrency(opp.price)}</span>
                          )}
                          {opp.duration_minutes && (
                            <span>{opp.duration_minutes} min</span>
                          )}
                          {opp.location && (
                            <span>{opp.location}</span>
                          )}
                        </div>
                        {opp.match_factors && opp.match_factors.length > 0 && (
                          <div className="match-factors">
                            {opp.match_factors.slice(0, 2).map((factor, idx) => (
                              <span key={idx} className="match-tag">✓ {factor}</span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="no-upsells">
                    <p>No upsell opportunities found for this guest.</p>
                  </div>
                )}
              </div>
            </>
          ) : selectedGuest ? (
            <div className="loading-profile">
              <p>Loading guest profile...</p>
            </div>
          ) : (
            <div className="no-profile-selected">
              <p>Select a guest from the search results to view their profile</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default GuestProfiles;
