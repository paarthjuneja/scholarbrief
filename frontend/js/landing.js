/**
 * ScholarBrief — Landing Page JavaScript
 * Handles: nav scroll, scroll reveal, typewriter, agent network
 * live label cycling, terminal line stagger animation.
 */

document.addEventListener('DOMContentLoaded', () => {

  // ─── Nav scroll state ────────────────────────────────────
  const nav = document.getElementById('nav');
  const onScroll = () => {
    nav.classList.toggle('scrolled', window.scrollY > 20);
  };
  window.addEventListener('scroll', onScroll, { passive: true });


  // ─── Intersection observer: reveal on scroll ─────────────
  const revealEls = document.querySelectorAll('.reveal');
  const revealObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('visible');
        revealObserver.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12 });

  revealEls.forEach(el => revealObserver.observe(el));


  // ─── Typewriter effect on hero title ─────────────────────
  const typewriterEl = document.getElementById('hero-typewriter');
  if (typewriterEl) {
    const phrases = [
      'the speed of\nthought.',
      'the depth of\nexpertise.',
      'the scale of\nmachines.',
      'the speed of\nthought.',
    ];
    let phraseIdx = 0;
    let charIdx = 0;
    let isDeleting = false;
    let pauseTimer = null;

    const renderHTML = (text) => {
      return text.split('\n').join('<br/>');
    };

    const tick = () => {
      const phrase = phrases[phraseIdx];

      if (!isDeleting) {
        charIdx++;
        typewriterEl.innerHTML = renderHTML(phrase.slice(0, charIdx))
          + '<span class="cursor-blink">▊</span>';

        if (charIdx === phrase.length) {
          // Pause at end
          isDeleting = true;
          pauseTimer = setTimeout(tick, 2800);
          return;
        }
        setTimeout(tick, 55);
      } else {
        charIdx = Math.max(0, charIdx - 2);
        typewriterEl.innerHTML = renderHTML(phrase.slice(0, charIdx))
          + '<span class="cursor-blink">▊</span>';

        if (charIdx === 0) {
          isDeleting = false;
          phraseIdx = (phraseIdx + 1) % phrases.length;
          setTimeout(tick, 300);
          return;
        }
        setTimeout(tick, 28);
      }
    };

    // Start after hero reveal delay
    setTimeout(tick, 900);
  }


  // ─── Agent live label cycling ─────────────────────────────
  const liveText = document.getElementById('agent-live-text');
  if (liveText) {
    const thoughts = [
      'orchestrator.plan()',
      'document.extract_claims()',
      'literature.search_arxiv()',
      'graph.add_node("BERT")',
      'insight.detect_gaps()',
      'reviewer.evaluate()',
      'report.generate_summary()',
      'orchestrator.coordinate()',
      'literature.validate_sota()',
      'graph.build_edge("improves")',
    ];
    let idx = 0;
    setInterval(() => {
      idx = (idx + 1) % thoughts.length;
      liveText.style.opacity = '0';
      setTimeout(() => {
        liveText.textContent = thoughts[idx];
        liveText.style.opacity = '1';
      }, 200);
    }, 2000);

    liveText.style.transition = 'opacity 0.2s ease';
  }


  // ─── Terminal lines stagger on scroll ─────────────────────
  const terminalBody = document.getElementById('terminal-body');
  if (terminalBody) {
    const lines = terminalBody.querySelectorAll('.terminal-line');
    lines.forEach((line, i) => {
      line.style.animationDelay = `${i * 120}ms`;
      line.style.opacity = '0';
    });

    const termObserver = new IntersectionObserver((entries) => {
      entries.forEach(entry => {
        if (entry.isIntersecting) {
          lines.forEach((line, i) => {
            setTimeout(() => {
              line.style.opacity = '1';
            }, i * 120);
          });
          termObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.2 });

    termObserver.observe(terminalBody);
  }


  // ─── Export tabs interactive ──────────────────────────────
  const exportTabs = document.querySelectorAll('.export-tab');
  exportTabs.forEach(tab => {
    tab.addEventListener('click', () => {
      exportTabs.forEach(t => t.classList.remove('export-tab--active'));
      tab.classList.add('export-tab--active');
    });
  });


  // ─── Agent card hover: highlight connected node in SVG ────
  const agentCards = document.querySelectorAll('.agent-card[data-agent]');
  agentCards.forEach(card => {
    const agentKey = card.dataset.agent;
    const nodeEl = document.getElementById(`node-${agentKey}`);

    card.addEventListener('mouseenter', () => {
      if (nodeEl) {
        nodeEl.querySelector('rect').style.stroke = 'var(--amber)';
        nodeEl.querySelector('rect').style.fill = 'rgba(200,169,110,0.12)';
      }
    });

    card.addEventListener('mouseleave', () => {
      if (nodeEl) {
        nodeEl.querySelector('rect').style.stroke = '';
        nodeEl.querySelector('rect').style.fill = '';
      }
    });
  });

});
