// Frontend JavaScript for AI Job Finder Agent

const API_BASE = '/api';

// State management
let currentPage = 1;
let currentFilters = {};
let currentJobId = null;

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    initializeEventListeners();
    loadJobs();
    loadFilterOptions();
});

// Event Listeners
function initializeEventListeners() {
    // Search button
    document.getElementById('search-btn').addEventListener('click', handleSearch);
    
    // Filter buttons
    document.getElementById('apply-filters-btn').addEventListener('click', applyFilters);
    document.getElementById('clear-filters-btn').addEventListener('click', clearFilters);
    
    // Export buttons
    document.getElementById('export-csv-btn').addEventListener('click', () => exportJobs('csv'));
    document.getElementById('export-json-btn').addEventListener('click', () => exportJobs('json'));
    
    // Pagination
    document.getElementById('prev-page-btn').addEventListener('click', () => changePage(-1));
    document.getElementById('next-page-btn').addEventListener('click', () => changePage(1));
    
    // Cover letter modal
    const modal = document.getElementById('cover-letter-modal');
    document.querySelector('.close').addEventListener('click', closeModal);
    document.getElementById('close-modal-btn').addEventListener('click', closeModal);
    document.getElementById('generate-cover-letter-btn').addEventListener('click', generateCoverLetter);
    document.getElementById('copy-cover-letter-btn').addEventListener('click', copyCoverLetter);
    
    // Close modal when clicking outside
    window.addEventListener('click', (event) => {
        if (event.target === modal) {
            closeModal();
        }
    });
}

// Load jobs from API
async function loadJobs(filters = {}, page = 1) {
    const loading = document.getElementById('loading');
    const tbody = document.getElementById('jobs-tbody');
    
    loading.style.display = 'block';
    tbody.innerHTML = '';
    
    try {
        const params = new URLSearchParams({
            limit: 20,
            offset: (page - 1) * 20,
            ...filters
        });
        
        // Handle array parameters
        if (filters.platform) {
            params.delete('platform');
            filters.platform.forEach(p => params.append('platform', p));
        }
        
        const response = await fetch(`${API_BASE}/jobs?${params}`);
        const data = await response.json();
        
        if (data.jobs && data.jobs.length > 0) {
            displayJobs(data.jobs);
            updatePagination(data.total, page);
        } else {
            tbody.innerHTML = '<tr><td colspan="7" class="empty-state">No jobs found. Try adjusting your filters or search for new jobs!</td></tr>';
            updatePagination(0, page);
        }
    } catch (error) {
        console.error('Error loading jobs:', error);
        tbody.innerHTML = '<tr><td colspan="7" class="empty-state">Error loading jobs. Please try again.</td></tr>';
    } finally {
        loading.style.display = 'none';
    }
}

// Display jobs in table
function displayJobs(jobs) {
    const tbody = document.getElementById('jobs-tbody');
    tbody.innerHTML = '';
    
    jobs.forEach(job => {
        const row = document.createElement('tr');
        row.innerHTML = `
            <td><strong>${escapeHtml(job.title)}</strong></td>
            <td>${escapeHtml(job.company)}</td>
            <td><span class="platform-badge">${escapeHtml(job.platform)}</span></td>
            <td>${escapeHtml(job.location || 'N/A')}</td>
            <td>${escapeHtml(job.salary || 'N/A')}</td>
            <td>${escapeHtml(job.job_type || 'N/A')}</td>
            <td>
                <button class="btn btn-primary btn-small" onclick="viewJob(${job.id})">View</button>
                <button class="btn btn-secondary btn-small" onclick="openCoverLetterModal(${job.id})">Cover Letter</button>
            </td>
        `;
        tbody.appendChild(row);
    });
}

// Update pagination controls
function updatePagination(total, page) {
    const prevBtn = document.getElementById('prev-page-btn');
    const nextBtn = document.getElementById('next-page-btn');
    const pageInfo = document.getElementById('page-info');
    
    const totalPages = Math.ceil(total / 20);
    currentPage = page;
    
    pageInfo.textContent = `Page ${page} of ${totalPages || 1}`;
    prevBtn.disabled = page <= 1;
    nextBtn.disabled = page >= totalPages;
}

// Change page
function changePage(delta) {
    const newPage = currentPage + delta;
    if (newPage >= 1) {
        loadJobs(currentFilters, newPage);
    }
}

// Handle search
async function handleSearch() {
    const keywords = document.getElementById('search-keywords').value;
    const location = document.getElementById('search-location').value;
    const platforms = Array.from(document.getElementById('search-platforms').selectedOptions).map(o => o.value);
    
    if (!keywords && !location) {
        alert('Please enter keywords or location to search');
        return;
    }
    
    const loading = document.getElementById('loading');
    loading.style.display = 'block';
    
    try {
        // Build request body - only include fields that have values
        const requestBody = {
            max_results: 10
        };
        
        if (keywords && keywords.trim()) {
            requestBody.keywords = keywords.trim();
        }
        
        if (location && location.trim()) {
            requestBody.location = location.trim();
        }
        
        if (platforms && platforms.length > 0) {
            requestBody.platforms = platforms;
        }
        
        const response = await fetch(`${API_BASE}/jobs/search`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify(requestBody)
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || `HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        
        if (data.success) {
            alert(`Search completed! Found ${data.jobs_found} jobs. Saved: ${data.saved}, Skipped: ${data.skipped}`);
            loadJobs();
        } else {
            alert(`Search completed but no jobs found. ${data.message || ''}`);
        }
    } catch (error) {
        console.error('Error searching:', error);
        alert('Error searching for jobs. Please try again.');
    } finally {
        loading.style.display = 'none';
    }
}

// Apply filters
function applyFilters() {
    const filters = {
        keywords: document.getElementById('filter-keywords').value || null,
        job_title: document.getElementById('filter-title').value || null,
        location: document.getElementById('filter-location').value || null,
        company: document.getElementById('filter-company').value || null,
        job_type: document.getElementById('filter-job-type').value || null,
        remote_status: document.getElementById('filter-remote').value || null,
    };
    
    const platformSelect = document.getElementById('filter-platform');
    const selectedPlatforms = Array.from(platformSelect.selectedOptions).map(o => o.value);
    if (selectedPlatforms.length > 0) {
        filters.platform = selectedPlatforms;
    }
    
    // Remove null values
    Object.keys(filters).forEach(key => {
        if (filters[key] === null || filters[key] === '') {
            delete filters[key];
        }
    });
    
    currentFilters = filters;
    currentPage = 1;
    loadJobs(filters, 1);
}

// Clear filters
function clearFilters() {
    document.getElementById('filter-keywords').value = '';
    document.getElementById('filter-title').value = '';
    document.getElementById('filter-location').value = '';
    document.getElementById('filter-company').value = '';
    document.getElementById('filter-platform').selectedIndex = -1;
    document.getElementById('filter-job-type').value = '';
    document.getElementById('filter-remote').value = '';
    
    currentFilters = {};
    currentPage = 1;
    loadJobs({}, 1);
}

// View job details
async function viewJob(jobId) {
    try {
        const response = await fetch(`${API_BASE}/jobs/${jobId}`);
        const job = await response.json();
        
        const details = `
            <h3>${escapeHtml(job.title)}</h3>
            <p><strong>Company:</strong> ${escapeHtml(job.company)}</p>
            <p><strong>Platform:</strong> ${escapeHtml(job.platform)}</p>
            <p><strong>Location:</strong> ${escapeHtml(job.location || 'N/A')}</p>
            <p><strong>Salary:</strong> ${escapeHtml(job.salary || 'N/A')}</p>
            <p><strong>Job Type:</strong> ${escapeHtml(job.job_type || 'N/A')}</p>
            <p><strong>Remote Status:</strong> ${escapeHtml(job.remote_status || 'N/A')}</p>
            <p><strong>Description:</strong></p>
            <div style="max-height: 300px; overflow-y: auto; padding: 10px; background: #f8fafc; border-radius: 6px;">
                ${escapeHtml(job.description || 'No description available')}
            </div>
            <p><a href="${escapeHtml(job.url)}" target="_blank">View Original Posting</a></p>
        `;
        
        alert(details.replace(/<[^>]*>/g, '')); // Simple alert, could be improved with a modal
    } catch (error) {
        console.error('Error viewing job:', error);
        alert('Error loading job details');
    }
}

// Open cover letter modal
async function openCoverLetterModal(jobId) {
    currentJobId = jobId;
    const modal = document.getElementById('cover-letter-modal');
    const jobInfo = document.getElementById('cover-letter-job-info');
    const result = document.getElementById('cover-letter-result');
    const loading = document.getElementById('cover-letter-loading');
    
    // Reset form
    document.getElementById('cover-letter-name').value = '';
    document.getElementById('cover-letter-skills').value = '';
    document.getElementById('cover-letter-resume').value = '';
    result.style.display = 'none';
    loading.style.display = 'none';
    
    // Load job info
    try {
        const response = await fetch(`${API_BASE}/jobs/${jobId}`);
        const job = await response.json();
        jobInfo.innerHTML = `
            <div style="background: #f8fafc; padding: 15px; border-radius: 8px; margin-bottom: 20px;">
                <h3>${escapeHtml(job.title)}</h3>
                <p><strong>Company:</strong> ${escapeHtml(job.company)}</p>
                <p><strong>Location:</strong> ${escapeHtml(job.location || 'N/A')}</p>
            </div>
        `;
    } catch (error) {
        console.error('Error loading job:', error);
        jobInfo.innerHTML = '<p>Error loading job information</p>';
    }
    
    modal.style.display = 'block';
}

// Close modal
function closeModal() {
    document.getElementById('cover-letter-modal').style.display = 'none';
    currentJobId = null;
}

// Generate cover letter
async function generateCoverLetter() {
    if (!currentJobId) {
        alert('No job selected');
        return;
    }
    
    const loading = document.getElementById('cover-letter-loading');
    const result = document.getElementById('cover-letter-result');
    const resultText = document.getElementById('cover-letter-text');
    
    loading.style.display = 'block';
    result.style.display = 'none';
    
    try {
        const params = new URLSearchParams({
            job_id: currentJobId,
            save: false
        });
        
        const name = document.getElementById('cover-letter-name').value;
        const skills = document.getElementById('cover-letter-skills').value;
        const resume = document.getElementById('cover-letter-resume').value;
        
        if (name) params.append('user_name', name);
        if (skills) params.append('user_skills', skills);
        if (resume) params.append('user_resume', resume);
        
        const response = await fetch(`${API_BASE}/cover-letters/generate?${params}`, {
            method: 'POST'
        });
        
        const data = await response.json();
        
        if (data.success) {
            resultText.textContent = data.cover_letter;
            result.style.display = 'block';
        } else {
            alert(`Error generating cover letter: ${data.detail || 'Unknown error'}`);
        }
    } catch (error) {
        console.error('Error generating cover letter:', error);
        alert('Error generating cover letter. Please try again.');
    } finally {
        loading.style.display = 'none';
    }
}

// Copy cover letter to clipboard
function copyCoverLetter() {
    const text = document.getElementById('cover-letter-text').textContent;
    navigator.clipboard.writeText(text).then(() => {
        alert('Cover letter copied to clipboard!');
    }).catch(err => {
        console.error('Error copying:', err);
        alert('Error copying to clipboard');
    });
}

// Export jobs
function exportJobs(format) {
    const params = new URLSearchParams(currentFilters);
    if (currentFilters.platform) {
        params.delete('platform');
        currentFilters.platform.forEach(p => params.append('platform', p));
    }
    
    window.location.href = `${API_BASE}/export/${format}?${params}`;
}

// Load filter options
async function loadFilterOptions() {
    try {
        const response = await fetch(`${API_BASE}/jobs/filters/options`);
        const options = await response.json();
        
        // Could populate dropdowns with options if needed
        console.log('Filter options loaded:', options);
    } catch (error) {
        console.error('Error loading filter options:', error);
    }
}

// Utility function to escape HTML
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

