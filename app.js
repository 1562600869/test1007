const API_BASE = '';

const LEVEL_ORDER = ['启蒙', '初级', '中级', '高级', '演奏级'];

async function api(url, options = {}) {
    const res = await fetch(API_BASE + url, {
        headers: { 'Content-Type': 'application/json' },
        ...options
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || '请求失败');
    return data;
}

function todayStr() {
    return new Date().toISOString().split('T')[0];
}

document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initForms();
    loadAll();
    setDefaultDates();
});

function setDefaultDates() {
    const today = todayStr();
    document.querySelectorAll('input[type="date"]').forEach(input => {
        if (!input.value) input.value = today;
    });
}

function initTabs() {
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tab = btn.dataset.tab;
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
            btn.classList.add('active');
            document.getElementById(tab).classList.add('active');
            
            if (tab === 'stats') {
                loadMonthlyStats();
            }
        });
    });
}

function initForms() {
    document.getElementById('studentForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        const data = Object.fromEntries(formData);
        try {
            await api('/api/students', { method: 'POST', body: JSON.stringify(data) });
            e.target.reset();
            setDefaultDates();
            loadStudents();
            loadStudentSelects();
        } catch (err) {
            alert(err.message);
        }
    });

    document.getElementById('pieceForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        const data = Object.fromEntries(formData);
        data.student_id = parseInt(data.student_id);
        try {
            await api('/api/pieces', { method: 'POST', body: JSON.stringify(data) });
            e.target.reset();
            setDefaultDates();
            loadPieces();
            loadMonthlyStats();
        } catch (err) {
            alert(err.message);
        }
    });

    document.getElementById('performanceForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const formData = new FormData(e.target);
        const data = Object.fromEntries(formData);
        const student_ids = Array.from(document.querySelectorAll('#perfStudentCheckboxes input:checked'))
            .map(cb => parseInt(cb.value));
        if (student_ids.length === 0) {
            alert('请至少选择一名参演学员');
            return;
        }
        data.student_ids = student_ids;
        try {
            await api('/api/performances', { method: 'POST', body: JSON.stringify(data) });
            e.target.reset();
            setDefaultDates();
            document.querySelectorAll('#perfStudentCheckboxes input').forEach(cb => cb.checked = false);
            loadPerformances();
        } catch (err) {
            alert(err.message);
        }
    });

    document.getElementById('filterStudent').addEventListener('change', (e) => {
        loadPieces(e.target.value);
    });

    document.getElementById('filterPerfStudent').addEventListener('change', (e) => {
        loadPerformances(e.target.value);
    });

    document.getElementById('getStudentStat').addEventListener('click', () => {
        const studentId = document.getElementById('statStudentSelect').value;
        if (studentId) loadStudentStat(studentId);
    });
}

async function loadAll() {
    await Promise.all([
        loadStudents(),
        loadPieces(),
        loadPerformances(),
        loadStudentSelects()
    ]);
}

async function loadStudents() {
    const students = await api('/api/students');
    const container = document.getElementById('studentList');
    
    if (students.length === 0) {
        container.innerHTML = '<div class="empty-state">暂无学员记录</div>';
        return;
    }

    container.innerHTML = `
        <table>
            <thead>
                <tr>
                    <th>ID</th>
                    <th>昵称</th>
                    <th>年龄组</th>
                    <th>当前级别</th>
                    <th>加入日期</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                ${students.map(s => `
                    <tr>
                        <td>${s.id}</td>
                        <td>${escapeHtml(s.nickname)}</td>
                        <td><span class="badge badge-age-${s.age_group}">${s.age_group}</span></td>
                        <td><span class="badge badge-level-${s.level}">${s.level}</span></td>
                        <td>${s.join_date}</td>
                        <td class="action-cell">
                            <select class="status-select" onchange="updateStudentLevel(${s.id}, this.value, '${s.level}')" title="晋升级别">
                                <option value="" disabled selected>晋升至...</option>
                                ${LEVEL_ORDER.filter(l => LEVEL_ORDER.indexOf(l) > LEVEL_ORDER.indexOf(s.level)).map(l => 
                                    `<option value="${l}">${l}</option>`
                                ).join('')}
                                ${LEVEL_ORDER.indexOf(s.level) === LEVEL_ORDER.length - 1 ? '<option value="" disabled>已达最高级</option>' : ''}
                            </select>
                            <button class="btn-danger" onclick="deleteStudent(${s.id})">删除</button>
                        </td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

async function loadPieces(studentId = '') {
    const url = studentId ? `/api/pieces?student_id=${studentId}` : '/api/pieces';
    const pieces = await api(url);
    const container = document.getElementById('pieceList');
    
    if (pieces.length === 0) {
        container.innerHTML = '<div class="empty-state">暂无曲目记录</div>';
        return;
    }

    container.innerHTML = `
        <table>
            <thead>
                <tr>
                    <th>学员</th>
                    <th>曲目名称</th>
                    <th>作曲家</th>
                    <th>风格</th>
                    <th>学习状态</th>
                    <th>开始日期</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                ${pieces.map(p => `
                    <tr>
                        <td>${escapeHtml(p.student_name || '')}</td>
                        <td>${escapeHtml(p.piece_name)}</td>
                        <td>${escapeHtml(p.composer || '-')}</td>
                        <td><span class="badge badge-style-${p.style}">${p.style}</span></td>
                        <td>
                            <select class="status-select" onchange="updatePieceStatus(${p.id}, this.value)">
                                ${['学习中','已掌握','暂停'].map(st => 
                                    `<option value="${st}" ${st === p.status ? 'selected' : ''}>${st}</option>`
                                ).join('')}
                            </select>
                        </td>
                        <td>${p.start_date}</td>
                        <td><button class="btn-danger" onclick="deletePiece(${p.id})">删除</button></td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

async function loadPerformances(studentId = '') {
    const url = studentId ? `/api/performances?student_id=${studentId}` : '/api/performances';
    const perfs = await api(url);
    const container = document.getElementById('performanceList');
    
    if (perfs.length === 0) {
        container.innerHTML = '<div class="empty-state">暂无演出记录</div>';
        return;
    }

    container.innerHTML = `
        <table>
            <thead>
                <tr>
                    <th>演出名称</th>
                    <th>日期</th>
                    <th>地点</th>
                    <th>参演学员</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                ${perfs.map(p => `
                    <tr>
                        <td>${escapeHtml(p.name)}</td>
                        <td>${p.date}</td>
                        <td>${escapeHtml(p.location)}</td>
                        <td>
                            <div class="student-tags">
                                ${p.students.map(s => 
                                    `<span class="student-tag">${escapeHtml(s.nickname)}</span>`
                                ).join('')}
                            </div>
                        </td>
                        <td><button class="btn-danger" onclick="deletePerformance(${p.id})">删除</button></td>
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

async function loadStudentSelects() {
    const students = await api('/api/students');
    
    const pieceSelect = document.getElementById('pieceStudentSelect');
    pieceSelect.innerHTML = students.length 
        ? students.map(s => `<option value="${s.id}">${escapeHtml(s.nickname)}</option>`).join('')
        : '<option value="">请先添加学员</option>';

    const filterSelect = document.getElementById('filterStudent');
    filterSelect.innerHTML = '<option value="">全部</option>' + 
        students.map(s => `<option value="${s.id}">${escapeHtml(s.nickname)}</option>`).join('');

    const statSelect = document.getElementById('statStudentSelect');
    statSelect.innerHTML = students.length 
        ? students.map(s => `<option value="${s.id}">${escapeHtml(s.nickname)}</option>`).join('')
        : '<option value="">请先添加学员</option>';

    const checkboxes = document.getElementById('perfStudentCheckboxes');
    checkboxes.innerHTML = students.length 
        ? students.map(s => `
            <label>
                <input type="checkbox" name="student_ids" value="${s.id}">
                ${escapeHtml(s.nickname)}
            </label>
        `).join('')
        : '<span style="color:#999">请先添加学员</span>';

    const filterPerfSelect = document.getElementById('filterPerfStudent');
    filterPerfSelect.innerHTML = '<option value="">全部</option>' + 
        students.map(s => `<option value="${s.id}">${escapeHtml(s.nickname)}</option>`).join('');
}

async function loadStudentStat(studentId) {
    const data = await api(`/api/student/stat?student_id=${studentId}`);
    const container = document.getElementById('studentStatResult');
    
    container.innerHTML = `
        <div class="stat-card">
            <h3>${escapeHtml(data.student.nickname)} - 已掌握曲目数量</h3>
            <div class="big-number">${data.mastered_count}</div>
        </div>
        <div class="stat-list">
            <h4>学习中曲目列表 (${data.learning_pieces.length})</h4>
            ${data.learning_pieces.length === 0 
                ? '<p style="color:#999">暂无学习中的曲目</p>'
                : `<ul>
                    ${data.learning_pieces.map(p => `
                        <li>
                            <strong>${escapeHtml(p.piece_name)}</strong>
                            ${p.composer ? `(${escapeHtml(p.composer)})` : ''}
                            <span class="badge badge-style-${p.style}">${p.style}</span>
                            <span style="color:#999; font-size:12px;">开始于 ${p.start_date}</span>
                        </li>
                    `).join('')}
                   </ul>`
            }
        </div>
    `;
}

async function loadMonthlyStats() {
    const data = await api('/api/monthly/style-stats');
    document.getElementById('monthlyStatsTitle').textContent = `${data.month} 各风格学习次数`;
    
    const container = document.getElementById('monthlyStyleStats');
    container.innerHTML = `
        <div class="style-stats">
            ${data.stats.map(s => `
                <div class="style-stat-item">
                    <div class="style-name"><span class="badge badge-style-${s.style}">${s.style}</span></div>
                    <div class="style-count">${s.count}</div>
                </div>
            `).join('')}
        </div>
    `;
}

async function updateStudentLevel(id, newLevel, currentLevel) {
    if (!newLevel) return;
    if (LEVEL_ORDER.indexOf(newLevel) <= LEVEL_ORDER.indexOf(currentLevel)) {
        alert(`级别只能晋升: 当前${currentLevel}，不能降级或保持为${newLevel}`);
        loadStudents();
        return;
    }
    if (!confirm(`确认将学员从 ${currentLevel} 晋升为 ${newLevel}？`)) {
        loadStudents();
        return;
    }
    try {
        await api(`/api/students/${id}`, { 
            method: 'PUT', 
            body: JSON.stringify({ level: newLevel }) 
        });
        loadStudents();
    } catch (err) {
        alert(err.message);
        loadStudents();
    }
}

async function updatePieceStatus(id, status) {
    try {
        await api(`/api/pieces/${id}`, { 
            method: 'PUT', 
            body: JSON.stringify({ status }) 
        });
        loadMonthlyStats();
    } catch (err) {
        alert(err.message);
        loadPieces(document.getElementById('filterStudent').value);
    }
}

async function deleteStudent(id) {
    if (!confirm('确定要删除该学员吗？相关的曲目记录和演出关联也会被删除。')) return;
    try {
        await api(`/api/students/${id}`, { method: 'DELETE' });
        loadStudents();
        loadPieces();
        loadPerformances();
        loadStudentSelects();
    } catch (err) {
        alert(err.message);
    }
}

async function deletePiece(id) {
    if (!confirm('确定要删除该曲目记录吗？')) return;
    try {
        await api(`/api/pieces/${id}`, { method: 'DELETE' });
        loadPieces(document.getElementById('filterStudent').value);
        loadMonthlyStats();
    } catch (err) {
        alert(err.message);
    }
}

async function deletePerformance(id) {
    if (!confirm('确定要删除该演出记录吗？')) return;
    try {
        await api(`/api/performances/${id}`, { method: 'DELETE' });
        loadPerformances();
    } catch (err) {
        alert(err.message);
    }
}

function escapeHtml(str) {
    if (!str) return '';
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}
