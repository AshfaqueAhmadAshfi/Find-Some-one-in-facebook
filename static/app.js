/**
 * FaceSearch - AI-Powered Face Recognition & Person Search
 * Frontend Application Logic
 */

// ==================== STATE ====================
let searchFile = null;
let analyzeFile = null;
let compareFile1 = null;
let compareFile2 = null;
let regFiles = [];

// ==================== INITIALIZATION ====================
document.addEventListener('DOMContentLoaded', () => {
    loadStats();

    // Click-to-upload for search zone
    document.getElementById('searchDropZone').addEventListener('click', (e) => {
        if (e.target.closest('.preview-remove')) return;
        document.getElementById('searchFileInput').click();
    });
});

// ==================== NAVIGATION ====================
function showSection(section) {
    // Hide all sections
    document.querySelectorAll('.section').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('.nav-link').forEach(n => n.classList.remove('active'));

    // Show selected
    document.getElementById(`section-${section}`).classList.add('active');
    document.querySelector(`[data-section="${section}"]`).classList.add('active');

    // Load data if needed
    if (section === 'database') loadPersons();
}

// ==================== DRAG & DROP ====================
function handleDragOver(e) {
    e.preventDefault();
    e.stopPropagation();
    e.currentTarget.classList.add('dragover');
}

function handleDragLeave(e) {
    e.preventDefault();
    e.stopPropagation();
    e.currentTarget.classList.remove('dragover');
}

function handleDrop(e, inputId) {
    e.preventDefault();
    e.stopPropagation();
    e.currentTarget.classList.remove('dragover');

    const files = e.dataTransfer.files;
    if (files.length > 0) {
        const input = document.getElementById(inputId);
        // Trigger appropriate handler based on input
        if (inputId === 'searchFileInput') {
            searchFile = files[0];
            showPreview(files[0], 'searchPreview', 'searchPreviewImg', 'searchUploadContent');
            document.getElementById('searchBtn').disabled = false;
        } else if (inputId === 'analyzeFileInput') {
            analyzeFile = files[0];
            showPreview(files[0], 'analyzePreview', 'analyzePreviewImg', 'analyzeUploadContent');
            document.getElementById('analyzeBtn').disabled = false;
        } else if (inputId === 'compare1Input') {
            compareFile1 = files[0];
            showPreview(files[0], 'compare1Preview', 'compare1PreviewImg');
            checkCompareReady();
        } else if (inputId === 'compare2Input') {
            compareFile2 = files[0];
            showPreview(files[0], 'compare2Preview', 'compare2PreviewImg');
            checkCompareReady();
        } else if (inputId === 'regFileInput') {
            handleRegImageFiles(files);
        }
    }
}

// ==================== FILE PREVIEW ====================
function showPreview(file, previewId, imgId, hideContentId) {
    const reader = new FileReader();
    reader.onload = (e) => {
        document.getElementById(imgId).src = e.target.result;
        document.getElementById(previewId).style.display = 'block';
        if (hideContentId) {
            document.getElementById(hideContentId).style.display = 'none';
        }
    };
    reader.readAsDataURL(file);
}

// ==================== SEARCH ====================
function handleSearchUpload(input) {
    if (input.files.length > 0) {
        searchFile = input.files[0];
        showPreview(searchFile, 'searchPreview', 'searchPreviewImg', 'searchUploadContent');
        document.getElementById('searchBtn').disabled = false;
    }
}

function clearSearchPreview() {
    searchFile = null;
    document.getElementById('searchPreview').style.display = 'none';
    document.getElementById('searchUploadContent').style.display = 'flex';
    document.getElementById('searchBtn').disabled = true;
    document.getElementById('searchFileInput').value = '';
}

async function performSearch() {
    if (!searchFile) return;

    const btn = document.getElementById('searchBtn');
    const loader = document.getElementById('searchLoader');
    const btnText = btn.querySelector('span');

    btn.disabled = true;
    loader.style.display = 'block';
    btnText.textContent = 'Searching...';

    try {
        const formData = new FormData();
        formData.append('image', searchFile);

        const response = await fetch('/api/search', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();
        displaySearchResults(data);

        if (data.success) {
            showToast(data.message, data.total_matches > 0 ? 'success' : 'info');
        } else {
            showToast(data.message, 'error');
        }

    } catch (error) {
        showToast('Search failed: ' + error.message, 'error');
    } finally {
        btn.disabled = false;
        loader.style.display = 'none';
        btnText.textContent = 'Search Face';
    }
}

function displaySearchResults(data) {
    const container = document.getElementById('searchResults');
    container.style.display = 'block';

    // Results count
    const count = document.getElementById('resultsCount');
    count.textContent = `${data.total_matches || 0} match(es)`;

    // Face analysis
    const analysisCard = document.getElementById('faceAnalysisCard');
    const analysisGrid = document.getElementById('analysisGrid');

    if (data.face_analysis) {
        analysisCard.style.display = 'block';
        const fa = data.face_analysis;
        analysisGrid.innerHTML = `
            <div class="analysis-item">
                <div class="label">Age</div>
                <div class="value">${fa.age || 'N/A'}</div>
            </div>
            <div class="analysis-item">
                <div class="label">Gender</div>
                <div class="value">${fa.gender || 'N/A'}</div>
            </div>
            <div class="analysis-item">
                <div class="label">Emotion</div>
                <div class="value">${fa.emotion || 'N/A'}</div>
            </div>
            <div class="analysis-item">
                <div class="label">Race</div>
                <div class="value">${fa.race || 'N/A'}</div>
            </div>
        `;
    } else {
        analysisCard.style.display = 'none';
    }

    // Annotated image
    const detectedCard = document.getElementById('detectedImageCard');
    if (data.annotated_image) {
        detectedCard.style.display = 'block';
        document.getElementById('detectedImage').src = `/searches/${data.annotated_image}`;
    }

    // Matches
    const matchesGrid = document.getElementById('matchesGrid');
    const noResults = document.getElementById('noResults');

    if (data.matches && data.matches.length > 0) {
        noResults.style.display = 'none';
        matchesGrid.innerHTML = data.matches.map(match => {
            const scoreClass = match.similarity >= 70 ? 'high' : match.similarity >= 40 ? 'medium' : 'low';
            const thumbnail = match.thumbnail ? `/uploads/${match.thumbnail}` : '';
            return `
                <div class="match-card" onclick="showPersonModal(${match.person_id})">
                    ${thumbnail ? `<img class="match-card-image" src="${thumbnail}" alt="${match.name}">` :
                    `<div class="match-card-image" style="display:flex;align-items:center;justify-content:center;color:var(--text-muted);">No Image</div>`}
                    <div class="match-card-score ${scoreClass}">${match.similarity}%</div>
                    <div class="match-card-body">
                        <div class="match-card-name">${match.name}</div>
                        <div class="match-card-info">
                            ${match.email ? `<span>📧 ${match.email}</span>` : ''}
                            ${match.phone ? `<span>📱 ${match.phone}</span>` : ''}
                            <span>Rank #${match.rank}</span>
                        </div>
                    </div>
                </div>
            `;
        }).join('');
    } else {
        noResults.style.display = 'block';
        matchesGrid.innerHTML = '';
    }

    // Scroll to results
    container.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ==================== REGISTER ====================
function handleRegImages(input) {
    handleRegImageFiles(input.files);
}

function handleRegImageFiles(files) {
    const previews = document.getElementById('regImagePreviews');

    for (let file of files) {
        regFiles.push(file);
        const reader = new FileReader();
        reader.onload = (e) => {
            const img = document.createElement('img');
            img.src = e.target.result;
            img.className = 'preview-thumb';
            img.title = file.name;
            previews.appendChild(img);
        };
        reader.readAsDataURL(file);
    }
}

async function handleRegister(e) {
    e.preventDefault();

    if (regFiles.length === 0) {
        showToast('Please upload at least one face image!', 'error');
        return;
    }

    const btn = document.getElementById('registerBtn');
    const loader = document.getElementById('regLoader');
    const btnText = btn.querySelector('span');

    btn.disabled = true;
    loader.style.display = 'block';
    btnText.textContent = 'Registering...';

    try {
        const formData = new FormData();
        formData.append('name', document.getElementById('regName').value);
        formData.append('email', document.getElementById('regEmail').value);
        formData.append('phone', document.getElementById('regPhone').value);
        formData.append('address', document.getElementById('regAddress').value);
        formData.append('social_links', document.getElementById('regSocial').value);
        formData.append('notes', document.getElementById('regNotes').value);

        for (let file of regFiles) {
            formData.append('images', file);
        }

        const response = await fetch('/api/register', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            showToast(data.message, 'success');
            document.getElementById('registerForm').reset();
            document.getElementById('regImagePreviews').innerHTML = '';
            regFiles = [];
            loadStats();
        } else {
            showToast('Registration failed', 'error');
        }

    } catch (error) {
        showToast('Registration failed: ' + error.message, 'error');
    } finally {
        btn.disabled = false;
        loader.style.display = 'none';
        btnText.textContent = 'Register Person';
    }
}

// ==================== DATABASE ====================
async function loadPersons() {
    const grid = document.getElementById('personsGrid');
    const empty = document.getElementById('dbEmpty');
    const loading = document.getElementById('dbLoading');

    if (loading) loading.style.display = 'block';
    empty.style.display = 'none';

    try {
        const response = await fetch('/api/persons');
        const data = await response.json();

        if (loading) loading.style.display = 'none';

        if (data.persons && data.persons.length > 0) {
            grid.innerHTML = data.persons.map(person => {
                const thumbnail = person.thumbnail ? `/uploads/${person.thumbnail}` : '';
                return `
                    <div class="person-card" onclick="showPersonModal(${person.id})">
                        ${thumbnail ?
                        `<img class="person-card-image" src="${thumbnail}" alt="${person.name}">` :
                        `<div class="person-card-image" style="display:flex;align-items:center;justify-content:center;color:var(--text-muted);font-size:32px;">👤</div>`
                    }
                        <div class="person-card-body">
                            <div class="person-card-name">${person.name}</div>
                            <div class="person-card-meta">${person.image_count} image(s) • ID: ${person.id}</div>
                            <div class="person-card-actions">
                                <button class="btn-sm" onclick="event.stopPropagation(); showPersonModal(${person.id})">View</button>
                                <button class="btn-sm danger" onclick="event.stopPropagation(); deletePerson(${person.id}, '${person.name}')">Delete</button>
                            </div>
                        </div>
                    </div>
                `;
            }).join('');
            empty.style.display = 'none';
        } else {
            grid.innerHTML = '';
            empty.style.display = 'block';
        }

    } catch (error) {
        if (loading) loading.style.display = 'none';
        grid.innerHTML = '';
        empty.style.display = 'block';
    }

    loadStats();
}

async function deletePerson(id, name) {
    if (!confirm(`Are you sure you want to delete "${name}"?`)) return;

    try {
        const response = await fetch(`/api/persons/${id}`, { method: 'DELETE' });
        const data = await response.json();

        if (data.success) {
            showToast(data.message, 'success');
            loadPersons();
        }
    } catch (error) {
        showToast('Delete failed: ' + error.message, 'error');
    }
}

async function showPersonModal(personId) {
    try {
        const response = await fetch(`/api/persons/${personId}`);
        const data = await response.json();

        if (data.success && data.person) {
            const person = data.person;
            const modal = document.getElementById('personModal');
            const body = document.getElementById('modalBody');

            const thumbnail = person.images && person.images.length > 0 ?
                `/uploads/${person.images[0].image_path}` : '';

            body.innerHTML = `
                <div class="modal-person-header">
                    ${thumbnail ?
                    `<img class="modal-person-avatar" src="${thumbnail}" alt="${person.name}">` :
                    `<div class="modal-person-avatar" style="display:flex;align-items:center;justify-content:center;background:var(--bg-card);font-size:28px;">👤</div>`
                }
                    <div>
                        <div class="modal-person-name">${person.name}</div>
                        <div class="modal-person-id">ID: ${person.id} • Registered: ${new Date(person.created_at).toLocaleDateString()}</div>
                    </div>
                </div>
                <div class="modal-info-grid">
                    ${person.email ? `
                        <div class="modal-info-item">
                            <span class="modal-info-label">Email</span>
                            <span class="modal-info-value">${person.email}</span>
                        </div>
                    ` : ''}
                    ${person.phone ? `
                        <div class="modal-info-item">
                            <span class="modal-info-label">Phone</span>
                            <span class="modal-info-value">${person.phone}</span>
                        </div>
                    ` : ''}
                    ${person.address ? `
                        <div class="modal-info-item">
                            <span class="modal-info-label">Address</span>
                            <span class="modal-info-value">${person.address}</span>
                        </div>
                    ` : ''}
                    ${person.social_links ? `
                        <div class="modal-info-item">
                            <span class="modal-info-label">Social Links</span>
                            <span class="modal-info-value">${person.social_links}</span>
                        </div>
                    ` : ''}
                    ${person.notes ? `
                        <div class="modal-info-item">
                            <span class="modal-info-label">Notes</span>
                            <span class="modal-info-value">${person.notes}</span>
                        </div>
                    ` : ''}
                </div>
                ${person.images && person.images.length > 0 ? `
                    <h4 style="margin-top:20px;margin-bottom:8px;font-size:13px;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.06em;">Face Images (${person.images.length})</h4>
                    <div class="modal-images">
                        ${person.images.map(img => `
                            <img class="modal-image-thumb" src="/uploads/${img.image_path}" alt="Face" onclick="window.open('/uploads/${img.image_path}', '_blank')">
                        `).join('')}
                    </div>
                ` : ''}
            `;

            modal.style.display = 'flex';
        }
    } catch (error) {
        showToast('Failed to load person details', 'error');
    }
}

function closeModal(e) {
    if (e.target === e.currentTarget) {
        e.currentTarget.style.display = 'none';
    }
}

// ==================== ANALYZE ====================
function handleAnalyzeUpload(input) {
    if (input.files.length > 0) {
        analyzeFile = input.files[0];
        showPreview(analyzeFile, 'analyzePreview', 'analyzePreviewImg', 'analyzeUploadContent');
        document.getElementById('analyzeBtn').disabled = false;
    }
}

function clearAnalyzePreview() {
    analyzeFile = null;
    document.getElementById('analyzePreview').style.display = 'none';
    document.getElementById('analyzeUploadContent').style.display = 'flex';
    document.getElementById('analyzeBtn').disabled = true;
    document.getElementById('analyzeFileInput').value = '';
    document.getElementById('analyzeResults').style.display = 'none';
}

async function performAnalysis() {
    if (!analyzeFile) return;

    const btn = document.getElementById('analyzeBtn');
    const loader = document.getElementById('analyzeLoader');
    const btnText = btn.querySelector('span');

    btn.disabled = true;
    loader.style.display = 'block';
    btnText.textContent = 'Analyzing...';

    try {
        const formData = new FormData();
        formData.append('image', analyzeFile);

        const response = await fetch('/api/analyze', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success) {
            displayAnalysisResults(data);
            showToast(`${data.faces_detected} face(s) detected!`, 'success');
        } else {
            showToast('Analysis failed', 'error');
        }

    } catch (error) {
        showToast('Analysis failed: ' + error.message, 'error');
    } finally {
        btn.disabled = false;
        loader.style.display = 'none';
        btnText.textContent = 'Analyze Face';
    }
}

function displayAnalysisResults(data) {
    const container = document.getElementById('analyzeResults');
    container.style.display = 'block';

    // Show annotated image
    document.getElementById('analyzedImage').src = `/searches/${data.annotated_image}`;

    // Show analysis details
    const details = document.getElementById('analyzeDetails');

    if (data.analysis) {
        const a = data.analysis;
        details.innerHTML = `
            <div class="analyze-detail-card">
                <h4>Estimated Age</h4>
                <div class="value">${a.age || 'N/A'} years</div>
            </div>
            <div class="analyze-detail-card">
                <h4>Gender</h4>
                <div class="value">${a.gender || 'N/A'}</div>
                ${a.gender_confidence ? `
                    <div class="analyze-bar">
                        <div class="analyze-bar-fill" style="width: ${Math.max(...Object.values(a.gender_confidence))}%"></div>
                    </div>
                ` : ''}
            </div>
            <div class="analyze-detail-card">
                <h4>Dominant Emotion</h4>
                <div class="value">${a.emotion || 'N/A'}</div>
                ${a.emotion_scores ? `
                    <div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:4px;">
                        ${Object.entries(a.emotion_scores).sort((a, b) => b[1] - a[1]).slice(0, 4).map(([k, v]) => `
                            <span style="padding:2px 8px;background:rgba(99,102,241,0.1);border-radius:10px;font-size:11px;color:var(--text-secondary);">${k}: ${v.toFixed(1)}%</span>
                        `).join('')}
                    </div>
                ` : ''}
            </div>
            <div class="analyze-detail-card">
                <h4>Detected Race</h4>
                <div class="value">${a.race || 'N/A'}</div>
            </div>
            <div class="analyze-detail-card">
                <h4>Faces Detected</h4>
                <div class="value">${data.faces_detected}</div>
            </div>
        `;
    } else {
        details.innerHTML = `
            <div class="analyze-detail-card">
                <h4>Result</h4>
                <div class="value">No face detected</div>
                <p style="color:var(--text-secondary);font-size:13px;margin-top:4px;">Try uploading a clearer image</p>
            </div>
        `;
    }

    container.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ==================== COMPARE ====================
function handleCompareUpload(input, num) {
    if (input.files.length > 0) {
        if (num === 1) {
            compareFile1 = input.files[0];
            showPreview(compareFile1, 'compare1Preview', 'compare1PreviewImg');
            document.querySelector('#compare1DropZone .upload-content').style.display = 'none';
        } else {
            compareFile2 = input.files[0];
            showPreview(compareFile2, 'compare2Preview', 'compare2PreviewImg');
            document.querySelector('#compare2DropZone .upload-content').style.display = 'none';
        }
        checkCompareReady();
    }
}

function clearComparePreview(num) {
    if (num === 1) {
        compareFile1 = null;
        document.getElementById('compare1Preview').style.display = 'none';
        document.querySelector('#compare1DropZone .upload-content').style.display = 'flex';
        document.getElementById('compare1Input').value = '';
    } else {
        compareFile2 = null;
        document.getElementById('compare2Preview').style.display = 'none';
        document.querySelector('#compare2DropZone .upload-content').style.display = 'flex';
        document.getElementById('compare2Input').value = '';
    }
    checkCompareReady();
    document.getElementById('compareResults').style.display = 'none';
}

function checkCompareReady() {
    document.getElementById('compareBtn').disabled = !(compareFile1 && compareFile2);
}

async function performCompare() {
    if (!compareFile1 || !compareFile2) return;

    const btn = document.getElementById('compareBtn');
    const loader = document.getElementById('compareLoader');
    const btnText = btn.querySelector('span');

    btn.disabled = true;
    loader.style.display = 'block';
    btnText.textContent = 'Comparing...';

    try {
        const formData = new FormData();
        formData.append('image1', compareFile1);
        formData.append('image2', compareFile2);

        const response = await fetch('/api/compare', {
            method: 'POST',
            body: formData
        });

        const data = await response.json();

        if (data.success && data.result) {
            displayCompareResults(data.result);
        } else {
            showToast('Comparison failed', 'error');
        }

    } catch (error) {
        showToast('Comparison failed: ' + error.message, 'error');
    } finally {
        btn.disabled = false;
        loader.style.display = 'none';
        btnText.textContent = 'Compare Faces';
    }
}

function displayCompareResults(result) {
    const container = document.getElementById('compareResults');
    container.style.display = 'block';

    const similarity = result.similarity || 0;

    // Animate ring
    const ring = document.getElementById('compareRing');
    const circumference = 534;
    const offset = circumference - (circumference * similarity / 100);

    setTimeout(() => {
        ring.style.strokeDashoffset = offset;
        ring.style.stroke = similarity >= 60 ? '#10b981' : similarity >= 30 ? '#f59e0b' : '#ef4444';
    }, 100);

    // Score
    const scoreEl = document.getElementById('compareScore');
    animateNumber(scoreEl, 0, similarity, 1500);

    // Verdict
    const verdict = document.getElementById('compareVerdict');
    if (result.verified) {
        verdict.className = 'compare-verdict match';
        verdict.textContent = '✅ Same Person!';
    } else {
        verdict.className = 'compare-verdict no-match';
        verdict.textContent = '❌ Different Persons';
    }

    // Details
    document.getElementById('compareDetails').innerHTML = `
        <p>Distance: ${result.distance?.toFixed(4) || 'N/A'} | Threshold: ${result.threshold?.toFixed(4) || 'N/A'}</p>
    `;

    container.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function animateNumber(element, start, end, duration) {
    const startTime = performance.now();

    function update(currentTime) {
        const progress = Math.min((currentTime - startTime) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
        const current = Math.round(start + (end - start) * eased);
        element.textContent = current + '%';

        if (progress < 1) {
            requestAnimationFrame(update);
        }
    }

    requestAnimationFrame(update);
}

// ==================== STATS ====================
async function loadStats() {
    try {
        const response = await fetch('/api/stats');
        const data = await response.json();

        if (data.success && data.stats) {
            document.getElementById('totalPersons').textContent = data.stats.total_persons;
            document.getElementById('statPersons').textContent = data.stats.total_persons;
            document.getElementById('statImages').textContent = data.stats.total_images;
            document.getElementById('statSearches').textContent = data.stats.total_searches;
            document.getElementById('statIndex').textContent = data.stats.faiss_index_size;
        }
    } catch (error) {
        // Stats API not available yet
    }
}

// ==================== TOAST NOTIFICATIONS ====================
function showToast(message, type = 'info') {
    const container = document.getElementById('toastContainer');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;

    const icons = {
        success: '✅',
        error: '❌',
        info: 'ℹ️'
    };

    toast.innerHTML = `
        <span>${icons[type] || 'ℹ️'}</span>
        <span>${message}</span>
    `;

    container.appendChild(toast);

    // Auto remove after 4 seconds
    setTimeout(() => {
        toast.classList.add('fadeOut');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}
