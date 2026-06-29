import { useState, useEffect } from 'react';
import { listServices, createService, updateService, deleteService, getService } from '../../api/client';
import './ServiceManagement.css';

const ServiceManagement = () => {
  const [services, setServices] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [editingService, setEditingService] = useState(null);
  const [formData, setFormData] = useState({
    name: '',
    description: '',
    category: '',
    service_type: '',
    location: '',
    price: '',
    duration_minutes: '',
    capacity: '',
    availability_hours: '',
  });
  const [deleteConfirm, setDeleteConfirm] = useState(null);

  useEffect(() => {
    loadServices();
  }, []);

  const loadServices = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listServices(null, null, 500);
      setServices(data);
    } catch (err) {
      setError('Failed to load services');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const resetForm = () => {
    setFormData({
      name: '',
      description: '',
      category: '',
      service_type: '',
      location: '',
      price: '',
      duration_minutes: '',
      capacity: '',
      availability_hours: '',
    });
    setEditingService(null);
    setShowForm(false);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const serviceData = {
        name: formData.name,
        description: formData.description || null,
        category: formData.category || null,
        service_type: formData.service_type || null,
        location: formData.location || null,
        price: formData.price ? parseFloat(formData.price) : null,
        duration_minutes: formData.duration_minutes ? parseInt(formData.duration_minutes) : null,
        capacity: formData.capacity ? parseInt(formData.capacity) : null,
        availability_hours: formData.availability_hours || null,
      };

      if (editingService) {
        await updateService(editingService.id, serviceData);
      } else {
        await createService(serviceData);
      }

      resetForm();
      await loadServices();
    } catch (err) {
      setError(editingService ? 'Failed to update service' : 'Failed to create service');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleEdit = async (serviceId) => {
    setLoading(true);
    setError(null);
    try {
      const service = await getService(serviceId);
      setFormData({
        name: service.name || '',
        description: service.description || '',
        category: service.category || '',
        service_type: service.service_type || '',
        location: service.location || '',
        price: service.price ? service.price.toString() : '',
        duration_minutes: service.duration_minutes ? service.duration_minutes.toString() : '',
        capacity: service.capacity ? service.capacity.toString() : '',
        availability_hours: service.availability_hours || '',
      });
      setEditingService(service);
      setShowForm(true);
    } catch (err) {
      setError('Failed to load service details');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (serviceId) => {
    setLoading(true);
    setError(null);
    try {
      await deleteService(serviceId);
      setDeleteConfirm(null);
      await loadServices();
    } catch (err) {
      setError('Failed to delete service');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="service-management">
      <div className="header">
        <h1>🔧 Service Management</h1>
        <p>Create, update, and delete hospitality services</p>
        <button 
          className="btn btn-primary"
          onClick={() => {
            resetForm();
            setShowForm(true);
          }}
          disabled={loading}
        >
          + Add New Service
        </button>
      </div>

      {error && <div className="error-message">{error}</div>}

      {showForm && (
        <div className="service-form-container">
          <div className="service-form">
            <div className="form-header">
              <h2>{editingService ? 'Edit Service' : 'Create New Service'}</h2>
              <button className="btn-close" onClick={resetForm}>×</button>
            </div>
            <form onSubmit={handleSubmit}>
              <div className="form-group">
                <label htmlFor="name">Name *</label>
                <input
                  type="text"
                  id="name"
                  name="name"
                  value={formData.name}
                  onChange={handleInputChange}
                  required
                  placeholder="Service name"
                />
              </div>

              <div className="form-group">
                <label htmlFor="description">Description</label>
                <textarea
                  id="description"
                  name="description"
                  value={formData.description}
                  onChange={handleInputChange}
                  rows="3"
                  placeholder="Service description"
                />
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="category">Category</label>
                  <input
                    type="text"
                    id="category"
                    name="category"
                    value={formData.category}
                    onChange={handleInputChange}
                    placeholder="e.g., Spa & Wellness, Dining"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="service_type">Service Type</label>
                  <input
                    type="text"
                    id="service_type"
                    name="service_type"
                    value={formData.service_type}
                    onChange={handleInputChange}
                    placeholder="e.g., Amenity, Experience"
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="location">Location</label>
                  <input
                    type="text"
                    id="location"
                    name="location"
                    value={formData.location}
                    onChange={handleInputChange}
                    placeholder="e.g., Pool Area, Spa Wing"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="price">Price ($)</label>
                  <input
                    type="number"
                    id="price"
                    name="price"
                    value={formData.price}
                    onChange={handleInputChange}
                    step="0.01"
                    min="0"
                    placeholder="0.00"
                  />
                </div>
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label htmlFor="duration_minutes">Duration (minutes)</label>
                  <input
                    type="number"
                    id="duration_minutes"
                    name="duration_minutes"
                    value={formData.duration_minutes}
                    onChange={handleInputChange}
                    min="0"
                    placeholder="e.g., 60"
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="capacity">Capacity</label>
                  <input
                    type="number"
                    id="capacity"
                    name="capacity"
                    value={formData.capacity}
                    onChange={handleInputChange}
                    min="0"
                    placeholder="Max capacity"
                  />
                </div>
              </div>

              <div className="form-group">
                <label htmlFor="availability_hours">Availability Hours</label>
                <input
                  type="text"
                  id="availability_hours"
                  name="availability_hours"
                  value={formData.availability_hours}
                  onChange={handleInputChange}
                  placeholder="e.g., 9:00-21:00, 24/7"
                />
              </div>

              <div className="form-actions">
                <button type="button" className="btn btn-secondary" onClick={resetForm}>
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={loading}>
                  {loading ? 'Saving...' : editingService ? 'Update Service' : 'Create Service'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {loading && !showForm && <div className="loading">Loading services...</div>}

      <div className="services-list">
        <h2>All Services ({services.length})</h2>
        {services.length === 0 && !loading && (
          <div className="no-services">
            <p>No services found. Create your first service!</p>
          </div>
        )}
        <div className="services-table">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Category</th>
                <th>Type</th>
                <th>Location</th>
                <th>Price</th>
                <th>Duration</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {services.map((service) => (
                <tr key={service.id}>
                  <td>
                    <strong>{service.name}</strong>
                    {service.description && (
                      <div className="description-preview">{service.description.substring(0, 50)}...</div>
                    )}
                  </td>
                  <td>{service.category || '-'}</td>
                  <td>{service.service_type || '-'}</td>
                  <td>{service.location || '-'}</td>
                  <td>{service.price !== null && service.price !== undefined ? `$${service.price.toFixed(2)}` : '-'}</td>
                  <td>{service.duration_minutes ? `${service.duration_minutes} min` : '-'}</td>
                  <td>
                    <div className="action-buttons">
                      <button 
                        className="btn btn-small btn-edit"
                        onClick={() => handleEdit(service.id)}
                        disabled={loading}
                      >
                        Edit
                      </button>
                      <button 
                        className="btn btn-small btn-delete"
                        onClick={() => setDeleteConfirm(service.id)}
                        disabled={loading}
                      >
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {deleteConfirm && (
        <div className="modal-overlay" onClick={() => setDeleteConfirm(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3>Confirm Delete</h3>
            <p>Are you sure you want to delete this service? This action cannot be undone.</p>
            <div className="modal-actions">
              <button 
                className="btn btn-secondary" 
                onClick={() => setDeleteConfirm(null)}
                disabled={loading}
              >
                Cancel
              </button>
              <button 
                className="btn btn-danger" 
                onClick={() => handleDelete(deleteConfirm)}
                disabled={loading}
              >
                {loading ? 'Deleting...' : 'Delete'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ServiceManagement;
