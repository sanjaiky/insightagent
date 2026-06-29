import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const getRecommendations = async (serviceId, method = null, limit = 5) => {
  const params = { limit };
  if (method) params.method = method;
  
  const response = await apiClient.get(`/recommendations/${serviceId}`, { params });
  return response.data;
};

export const getService = async (serviceId) => {
  const response = await apiClient.get(`/services/${serviceId}`);
  return response.data;
};

export const searchServices = async (query, limit = 20) => {
  const response = await apiClient.get('/services/search', {
    params: { q: query, limit },
  });
  return response.data;
};

export const listServices = async (category = null, serviceType = null, limit = 100) => {
  const params = { limit };
  if (category) params.category = category;
  if (serviceType) params.service_type = serviceType;
  
  const response = await apiClient.get('/services', { params });
  return response.data;
};

export const createService = async (serviceData) => {
  const response = await apiClient.post('/services', serviceData);
  return response.data;
};

export const updateService = async (serviceId, serviceData) => {
  const response = await apiClient.put(`/services/${serviceId}`, serviceData);
  return response.data;
};

export const deleteService = async (serviceId) => {
  await apiClient.delete(`/services/${serviceId}`);
};

export const searchGuests = async (query, limit = 50) => {
  const response = await apiClient.get('/guests/search', {
    params: { q: query, limit },
  });
  return response.data;
};

export const getGuestProfile = async (guestId, upsellLimit = 10) => {
  const response = await apiClient.get(`/guests/${guestId}`, {
    params: { upsell_limit: upsellLimit },
  });
  return response.data;
};
