/* ============================================================================
   YojanaMitra AI — Step-by-Step Profile Wizard
   ============================================================================ */
document.addEventListener('DOMContentLoaded', async () => {
  const form = document.getElementById('profileForm');
  if (!form) return;

  const alertBox = document.getElementById('wizardAlert');
  const btnNext = document.getElementById('btnNext');
  const btnBack = document.getElementById('btnBack');
  const btnSubmit = document.getElementById('btnSubmit');
  const btnReset = document.getElementById('btnReset');
  let step = 1;

  const PRESETS = {
    ladki: {
      display_name: 'Sunita Patil (Demo)', age: 32, gender: 'Female', state: 'Maharashtra',
      category: 'OBC', annual_income: 180000, occupation: 'Homemaker', education: 'Class 10',
      disability_status: 'No', owns_cultivable_land: 'No', has_pucca_house: 'No',
      is_income_tax_payer: 'No', is_govt_employee: 'No', is_artisan_trade: 'No',
      cap_admission: '', class12_above_80_pct: '',
    },
    sc_student: {
      display_name: 'Rohan Kamble (Demo)', age: 20, gender: 'Male', state: 'Maharashtra',
      category: 'SC', annual_income: 190000, occupation: 'Student', education: 'Undergraduate',
      disability_status: 'No', owns_cultivable_land: 'No', has_pucca_house: 'Yes',
      is_income_tax_payer: 'No', is_govt_employee: 'No', is_artisan_trade: 'No',
      cap_admission: 'Yes', class12_above_80_pct: 'Yes',
    },
    farmer: {
      display_name: 'Vilas Deshmukh (Demo)', age: 46, gender: 'Male', state: 'Maharashtra',
      category: 'General', annual_income: 140000, occupation: 'Farmer', education: 'Class 10',
      disability_status: 'No', owns_cultivable_land: 'Yes', has_pucca_house: 'Yes',
      is_income_tax_payer: 'No', is_govt_employee: 'No', is_artisan_trade: 'No',
      cap_admission: '', class12_above_80_pct: '',
    },
    senior: {
      display_name: 'Lakshmi Rao (Demo)', age: 72, gender: 'Female', state: 'Karnataka',
      category: 'General', annual_income: 1200000, occupation: 'Retired / Senior', education: 'Postgraduate',
      disability_status: 'No', owns_cultivable_land: 'No', has_pucca_house: 'Yes',
      is_income_tax_payer: 'Yes', is_govt_employee: 'No', is_artisan_trade: 'No',
      cap_admission: '', class12_above_80_pct: '',
    },
    pwd: {
      display_name: 'Prakash Jadhav (Demo)', age: 38, gender: 'Male', state: 'Maharashtra',
      category: 'SC', annual_income: 42000, occupation: 'Artisan / Craftsperson', education: 'Class 10',
      disability_status: 'Yes', owns_cultivable_land: 'No', has_pucca_house: 'No',
      is_income_tax_payer: 'No', is_govt_employee: 'No', is_artisan_trade: 'Yes',
      cap_admission: '', class12_above_80_pct: '',
    },
  };

  function showErr(msg) {
    alertBox.textContent = msg;
    alertBox.classList.toggle('hidden', !msg);
  }

  function renderStep() {
    document.querySelectorAll('[data-step-panel]').forEach((p) => {
      p.classList.toggle('hidden', Number(p.dataset.stepPanel) !== step);
    });
    document.querySelectorAll('[data-step-pill]').forEach((pill) => {
      const n = Number(pill.dataset.stepPill);
      pill.classList.toggle('active', n === step);
      pill.classList.toggle('done', n < step);
    });
    btnBack.classList.toggle('hidden', step === 1);
    btnNext.classList.toggle('hidden', step === 3);
    btnSubmit.classList.toggle('hidden', step !== 3);
  }

  function fillSelect(id, items) {
    const sel = document.getElementById(id);
    if (!sel) return;
    items.forEach((v) => {
      const opt = document.createElement('option');
      opt.value = v;
      opt.textContent = v;
      sel.appendChild(opt);
    });
  }

  function fillForm(data) {
    if (!data) return;
    Object.entries(data).forEach(([k, v]) => {
      const el = form.elements[k];
      if (el && v !== null && v !== undefined) el.value = String(v);
    });
  }

  // Load metadata options + existing profile (safe JSON parsing + clear server messages)
  const metaRes = await YM.apiFetch('/api/meta');
  if (metaRes.ok) {
    fillSelect('state', metaRes.data.states || []);
    fillSelect('occupation', metaRes.data.occupations || []);
    fillSelect('education', metaRes.data.education_levels || []);
    if (metaRes.data.db_connected === false && metaRes.data.warning) {
      showErr(`Database warning: ${metaRes.data.warning}`);
    }
  } else {
    showErr(metaRes.error || 'Could not load form metadata. Please check /api/health.');
  }

  const profRes = await YM.apiFetch('/api/profile');
  if (profRes.ok && profRes.data && profRes.data.profile) {
    fillForm(profRes.data.profile);
  } else if (!profRes.ok && (!metaRes.ok || metaRes.data.db_connected !== false)) {
    showErr(profRes.error || 'Could not load saved profile.');
  }

  document.querySelectorAll('[data-preset]').forEach((btn) => {
    btn.addEventListener('click', () => {
      fillForm(PRESETS[btn.dataset.preset]);
      showErr('');
      YM.toast('Sample citizen loaded! Review steps or click Next → Save.');
    });
  });

  btnNext.addEventListener('click', () => {
    showErr('');
    if (step === 1) {
      const age = form.elements.age.value;
      if (age && (Number(age) < 0 || Number(age) > 120)) {
        return showErr('Please enter a valid age between 0 and 120.');
      }
    }
    step = Math.min(3, step + 1);
    renderStep();
  });

  btnBack.addEventListener('click', () => {
    showErr('');
    step = Math.max(1, step - 1);
    renderStep();
  });

  btnReset.addEventListener('click', async () => {
    const res = await YM.apiFetch('/api/profile', { method: 'DELETE' });
    if (!res.ok) return showErr(res.error || 'Could not clear profile.');
    form.reset();
    step = 1;
    renderStep();
    showErr('');
    YM.toast('Profile cleared.');
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showErr('');
    const payload = { preferred_lang: YM.getLang() };
    Array.from(form.elements).forEach((el) => {
      if (el.name) payload[el.name] = el.value;
    });

    btnSubmit.disabled = true;
    const result = await YM.apiFetch('/api/profile', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    btnSubmit.disabled = false;

    if (!result.ok) {
      return showErr(result.error || 'Could not save profile.');
    }
    YM.toast('Profile saved! Loading matched schemes...');
    setTimeout(() => { window.location.href = '/schemes'; }, 450);
  });

  renderStep();
});
