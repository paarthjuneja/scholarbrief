/**
 * ScholarBrief — Knowledge Graph Visualization (D3.js)
 */

function renderGraph(graphData) {
    const container = document.getElementById('graph-container');
    container.hidden = false;
    document.getElementById('graph-placeholder').hidden = true;
    container.innerHTML = '';
  
    if (!graphData || !graphData.nodes.length) {
      container.innerHTML = '<p class="mono text-xs text-muted" style="padding:var(--sp-6);">Graph is empty.</p>';
      return;
    }
  
    const width = container.clientWidth;
    const height = container.clientHeight;
  
    // Colors based on Academic Noir theme
    const colorScale = {
      paper: '#c8a96e',       // amber
      author: '#6ec89e',      // green-ish
      dataset: '#6e8cc8',     // blue-ish
      model: '#c86e8c',       // pink-ish
      task: '#c88c6e',        // orange-ish
      keyword: '#888888',     // grey
      unknown: '#555555'
    };
  
    const svg = d3.select('#graph-container').append('svg')
      .attr('width', width)
      .attr('height', height)
      .attr('viewBox', [0, 0, width, height])
      .attr('style', 'max-width: 100%; height: auto;');
  
    // Add zoom
    const zoom = d3.zoom()
      .scaleExtent([0.1, 4])
      .on('zoom', (e) => {
        g.attr('transform', e.transform);
      });
    svg.call(zoom);
  
    const g = svg.append('g');
  
    const simulation = d3.forceSimulation(graphData.nodes)
      .force('link', d3.forceLink(graphData.links).id(d => d.id).distance(100))
      .force('charge', d3.forceManyBody().strength(-300))
      .force('center', d3.forceCenter(width / 2, height / 2))
      .force('collide', d3.forceCollide().radius(30));
  
    // Draw links
    const link = g.append('g')
      .attr('stroke', 'var(--border-1)')
      .attr('stroke-opacity', 0.6)
      .selectAll('line')
      .data(graphData.links)
      .join('line')
      .attr('stroke-width', 1.5);
  
    // Draw nodes
    const node = g.append('g')
      .attr('stroke', 'var(--bg-0)')
      .attr('stroke-width', 1.5)
      .selectAll('circle')
      .data(graphData.nodes)
      .join('circle')
      .attr('r', d => d.group === 'paper' ? 12 : 8)
      .attr('fill', d => colorScale[d.group] || colorScale.unknown)
      .style('cursor', 'pointer')
      .on('click', (event, d) => {
        if (window.openGraphChat) {
          window.openGraphChat(d.id, d.label);
        }
      })
      .call(drag(simulation));
  
    // Add titles
    node.append('title')
      .text(d => `[${d.group.toUpperCase()}] ${d.label}`);
  
    // Draw labels
    const label = g.append('g')
      .attr('class', 'labels')
      .selectAll('text')
      .data(graphData.nodes)
      .join('text')
      .attr('dy', -15)
      .attr('text-anchor', 'middle')
      .style('font-family', 'var(--font-mono)')
      .style('font-size', '10px')
      .style('fill', 'var(--text-1)')
      .style('pointer-events', 'none')
      .text(d => d.label.length > 20 ? d.label.substring(0,20)+'...' : d.label);
  
    simulation.on('tick', () => {
      link
        .attr('x1', d => d.source.x)
        .attr('y1', d => d.source.y)
        .attr('x2', d => d.target.x)
        .attr('y2', d => d.target.y);
  
      node
        .attr('cx', d => d.x)
        .attr('cy', d => d.y);
  
      label
        .attr('x', d => d.x)
        .attr('y', d => d.y);
    });
  
    function drag(simulation) {
      function dragstarted(event) {
        if (!event.active) simulation.alphaTarget(0.3).restart();
        event.subject.fx = event.subject.x;
        event.subject.fy = event.subject.y;
      }
      function dragged(event) {
        event.subject.fx = event.x;
        event.subject.fy = event.y;
      }
      function dragended(event) {
        if (!event.active) simulation.alphaTarget(0);
        event.subject.fx = null;
        event.subject.fy = null;
      }
      return d3.drag()
        .on('start', dragstarted)
        .on('drag', dragged)
        .on('end', dragended);
    }
  }
  
  // Expose globally
  window.renderGraph = renderGraph;
