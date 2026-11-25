// Inquiry button. Any element with data-open-inquiry opens a short form in a pop-up.
// Answers are emailed straight to partnerships@ through Basecamp's inquiry inbox; if that
// can't be reached, the visitor's email app opens with the answers filled in instead.
(function () {
  var TO = 'partnerships@normantalentgroup.com';
  // The test site is served by a Basecamp preview deployment, which has its own copy of the inbox.
  var ENDPOINT = /\.vercel\.app$/.test(location.hostname) ? '/api/inquiry' : 'https://basecamp.normantalentgroup.com/api/inquiry';
  var kind = document.body.getAttribute('data-inquiry') || 'creator';

  function options(list) { return '<option value="">Choose one</option>' + list.map(function (o) { return '<option>' + o + '</option>'; }).join(''); }
  var FOUND = kind === 'brand'
    ? ['Saw one of your creators\' posts', 'A creator on your roster told me', 'Referred by a colleague or another brand', 'An email from Norman', 'Google search', 'Instagram or TikTok', 'LinkedIn', 'AI assistant (ChatGPT, Claude, etc.)', 'We\'ve worked together before', 'Other']
    : ['A creator on the roster told me', 'Norman reached out to me', 'Saw NTG tagged or mentioned on social', 'Google search', 'AI assistant (ChatGPT, Claude, etc.)', 'A brand or agency mentioned NTG', 'Other'];
  var found = '<div class="full"><label for="iq-found">How did you find NTG?</label><select id="iq-found" name="Found NTG via" required>' + options(FOUND) + '</select></div>';

  var fields = kind === 'brand'
    ? '<div><label for="iq-name">Your name</label><input id="iq-name" name="Name" type="text" autocomplete="name" required></div>' +
      '<div><label for="iq-email">Work email</label><input id="iq-email" name="Email" type="email" autocomplete="email" required></div>' +
      '<div><label for="iq-brand">Brand</label><input id="iq-brand" name="Brand" type="text" autocomplete="organization" required></div>' +
      '<div><label for="iq-budget">Campaign budget</label><select id="iq-budget" name="Budget" required>' + options(['$2,500 to $5,000', '$5,000 to $15,000', '$15,000 to $50,000', '$50,000+', 'Not sure yet']) + '</select></div>' +
      '<div class="full"><label for="iq-msg">What are you promoting, and when?</label><textarea id="iq-msg" name="Campaign" required></textarea></div>' + found
    : '<div><label for="iq-name">Your name</label><input id="iq-name" name="Name" type="text" autocomplete="name" required></div>' +
      '<div><label for="iq-email">Email</label><input id="iq-email" name="Email" type="email" autocomplete="email" required></div>' +
      '<div class="full"><label for="iq-handle">Your handles</label><input id="iq-handle" name="Handles" type="text" placeholder="@you on Instagram, TikTok, YouTube" required></div>' +
      '<div class="full"><label for="iq-size">Your biggest following</label><select id="iq-size" name="Biggest following" required>' + options(['Under 20K', '20K to 50K', '50K to 100K', '100K to 250K', '250K to 1M', '1M+']) + '</select></div>' +
      '<div class="full"><label for="iq-msg">What are you working toward?</label><textarea id="iq-msg" name="Goals"></textarea></div>' + found;

  var title = kind === 'brand' ? 'Tell me about your campaign' : 'Tell me about your channels';
  var intro = kind === 'brand' ? '' : '<p class="inquiry-intro">I usually take on outdoor creators with 50K+ followers on Instagram or 20K+ subscribers on YouTube.</p>';
  var subjectBase = kind === 'brand' ? 'Campaign inquiry' : 'Representation inquiry';

  var dlg = document.createElement('dialog');
  dlg.className = 'inquiry';
  dlg.setAttribute('aria-labelledby', 'iq-title');
  dlg.innerHTML = '<form method="dialog" class="inquiry-close"><button aria-label="Close">&times;</button></form>' +
    '<p class="eyebrow">Inquiry</p><h2 id="iq-title">' + title + '</h2>' + intro +
    '<form class="inquiry-form" novalidate>' + fields +
    '<input class="iq-hp" type="text" name="_gotcha" tabindex="-1" autocomplete="off" aria-hidden="true">' +
    '<div class="full inquiry-foot"><button class="btn" type="submit">Send inquiry</button><p class="inquiry-note">Goes straight to Norman\'s inbox.</p></div>' +
    '<p class="full inquiry-done" hidden></p></form>';
  document.body.appendChild(dlg);

  document.querySelectorAll('[data-open-inquiry]').forEach(function (b) {
    b.addEventListener('click', function (e) { e.preventDefault(); if (dlg.showModal) dlg.showModal(); else location.href = 'mailto:' + TO; });
  });
  dlg.addEventListener('click', function (e) { if (e.target === dlg) dlg.close(); });

  var form = dlg.querySelector('.inquiry-form'), done = dlg.querySelector('.inquiry-done'), btn = form.querySelector('button[type=submit]');
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (!form.reportValidity()) return;
    if (form._gotcha.value) return; // bot trap
    var body = {}, lines = [];
    form.querySelectorAll('[name]').forEach(function (el) {
      if (el.name === '_gotcha' || !el.value) return;
      body[el.name] = el.value; lines.push(el.name + ': ' + el.value);
    });
    var who = body.Brand || body.Handles || body.Name;
    var subject = subjectBase + (who ? ': ' + who : '');
    body._subject = subject;
    function viaEmailApp() {
      location.href = 'mailto:' + TO + '?subject=' + encodeURIComponent(subject) + '&body=' + encodeURIComponent(lines.join('\n'));
      done.textContent = 'Your email app should have opened with your answers. Hit send and I\'ll reply personally.';
      done.hidden = false; btn.disabled = false; btn.textContent = 'Send inquiry';
    }
    btn.disabled = true; btn.textContent = 'Sending…';
    fetch(ENDPOINT, { method: 'POST', body: JSON.stringify(body), headers: { 'Content-Type': 'application/json', Accept: 'application/json' } })
      .then(function (r) {
        if (!r.ok) throw new Error(r.status);
        form.querySelectorAll('.inquiry-form > div').forEach(function (d) { d.hidden = true; });
        done.textContent = 'Thanks! Your inquiry is with Norman and he\'ll reply personally.'; done.hidden = false;
      })
      .catch(viaEmailApp);
  });
})();
