(function() {
  const searchInput = document.getElementById('search');
  const cards = document.querySelectorAll('.recipe-card');
  const tagBtns = document.querySelectorAll('.tag-btn');
  let activeTag = null;

  // Clear search on page load to prevent retaining previous entries
  window.addEventListener('load', () => {
    searchInput.value = '';
  });

  function filter() {
    const query = (searchInput.value || '').toLowerCase();
    let visibleCount = 0;

    cards.forEach(card => {
      const text = card.textContent.toLowerCase();
      const tags = (card.dataset.tags || '').toLowerCase();
      const matchesSearch = !query || text.includes(query);
      const matchesTag = !activeTag || tags.includes(activeTag.toLowerCase());
      const show = matchesSearch && matchesTag;
      card.style.display = show ? '' : 'none';
      if (show) visibleCount++;
    });

    // Hide empty categories
    document.querySelectorAll('.category-section').forEach(section => {
      const visible = section.querySelectorAll('.recipe-card:not([style*="display: none"])').length;
      section.style.display = visible > 0 ? '' : 'none';
    });

    // No results message
    let noRes = document.getElementById('no-results');
    if (!noRes) {
      noRes = document.createElement('p');
      noRes.id = 'no-results';
      noRes.className = 'no-results';
      noRes.textContent = 'No recipes match your search.';
      document.querySelector('main').appendChild(noRes);
    }
    noRes.style.display = visibleCount === 0 ? '' : 'none';
  }

  searchInput.addEventListener('input', filter);

  tagBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const tag = btn.dataset.tag;
      if (activeTag === tag) {
        activeTag = null;
        btn.classList.remove('active');
      } else {
        tagBtns.forEach(b => b.classList.remove('active'));
        activeTag = tag;
        btn.classList.add('active');
      }
      filter();
    });
  });
})();
