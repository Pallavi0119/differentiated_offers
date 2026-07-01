// Inject CSS dynamically for toggleable tool visibility
const style = document.createElement('style');
style.innerHTML = `
  .chat-container.hide-tools .tool-card,
  .chat-container.hide-tools .thought-block {
      display: none !important;
  }
`;
document.head.appendChild(style);

document.addEventListener("DOMContentLoaded", () => {
    const chatInput = document.getElementById("chat-input");
    const sendBtn = document.getElementById("send-btn");
    const messageList = document.getElementById("message-list");
    const welcomeScreen = document.getElementById("welcome-screen");
    const threadList = document.getElementById("thread-list");
    const menuToggle = document.getElementById("menu-toggle");
    const sidebar = document.querySelector(".sidebar");
    const hideToolsToggle = document.getElementById("hide-tool-calls-toggle");

    // Toggle Mobile Sidebar
    if (menuToggle && sidebar) {
        menuToggle.addEventListener("click", (e) => {
            e.stopPropagation();
            sidebar.classList.toggle("open");
        });
        document.addEventListener("click", () => {
            sidebar.classList.remove("open");
        });
    }

    // Toggle Tools Hide CSS Class
    if (hideToolsToggle) {
        hideToolsToggle.addEventListener("change", () => {
            const chatContainer = document.querySelector(".chat-container");
            if (hideToolsToggle.checked) {
                chatContainer.classList.add("hide-tools");
            } else {
                chatContainer.classList.remove("hide-tools");
            }
        });
    }

    // Active thread state
    let activeThreadId = null;

    // Load thread details
    async function loadThreadDetails(threadId) {
        messageList.innerHTML = "";
        if (welcomeScreen) {
            welcomeScreen.style.display = "none";
        }
        activeThreadId = threadId;

        // Add loading indicator
        const loadingDiv = document.createElement("div");
        loadingDiv.className = "chat-loading";
        loadingDiv.id = "agent-loading";
        loadingDiv.innerHTML = `<div class="spinner"></div> <span>Loading history...</span>`;
        messageList.appendChild(loadingDiv);
        messageList.scrollTop = messageList.scrollHeight;

        try {
            const res = await fetch(`/api/thread/${threadId}`);
            const spinner = document.getElementById("agent-loading");
            if (spinner) spinner.remove();

            if (res.ok) {
                const data = await res.json();
                
                // Add user query
                appendUserMessage(data.user_query);
                
                // Render agent thought & tool logs
                renderAgentLogs(data.logs);
                
                // Render final response
                appendAgentMessage(data.response, data.evaluation);
            } else {
                appendAgentMessage("Error: Failed to load thread details.");
            }
        } catch (e) {
            const spinner = document.getElementById("agent-loading");
            if (spinner) spinner.remove();
            appendAgentMessage("Error: Could not connect to load thread details.");
            console.error(e);
        }
    }

    // Fetch and render thread history
    async function loadThreads(selectFirst = false) {
        try {
            const res = await fetch("/api/threads");
            if (res.ok) {
                const threads = await res.json();
                threadList.innerHTML = "";
                if (threads.length === 0) {
                    threadList.innerHTML = `<div style="padding: 12px; color: #888; font-size: 0.85rem;">No evaluations yet</div>`;
                    return;
                }
                threads.forEach((t, index) => {
                    const item = document.createElement("div");
                    item.className = "thread-item";
                    if (activeThreadId === t.id || (activeThreadId === null && index === 0 && selectFirst)) {
                        item.classList.add("active");
                        if (activeThreadId === null && selectFirst) {
                            loadThreadDetails(t.id);
                        }
                    }
                    
                    const titleSpan = document.createElement("span");
                    titleSpan.className = "thread-title";
                    titleSpan.innerText = t.title;
                    
                    const deleteBtn = document.createElement("button");
                    deleteBtn.className = "delete-thread-btn";
                    deleteBtn.innerHTML = `<i class="fa-solid fa-trash-can"></i>`;
                    deleteBtn.title = "Delete Evaluation";
                    
                    deleteBtn.addEventListener("click", async (e) => {
                        e.stopPropagation();
                        if (confirm(`Are you sure you want to delete this evaluation?\n"${t.title}"`)) {
                            try {
                                const delRes = await fetch(`/api/thread/${t.id}`, { method: "DELETE" });
                                if (delRes.ok) {
                                    if (activeThreadId === t.id) {
                                        activeThreadId = null;
                                        messageList.innerHTML = "";
                                        if (welcomeScreen) {
                                            welcomeScreen.style.display = "flex";
                                        }
                                    }
                                    loadThreads(true);
                                } else {
                                    alert("Error: Failed to delete thread.");
                                }
                            } catch (err) {
                                console.error(err);
                                alert("Error: Could not connect to delete thread.");
                            }
                        }
                    });
                    
                    item.appendChild(titleSpan);
                    item.appendChild(deleteBtn);
                    
                    item.addEventListener("click", () => {
                        document.querySelectorAll(".thread-item").forEach(el => el.classList.remove("active"));
                        item.classList.add("active");
                        loadThreadDetails(t.id);
                    });
                    threadList.appendChild(item);
                });
            }
        } catch (e) {
            console.error("Error loading threads:", e);
        }
    }

    loadThreads();

    // Text area Auto-adjust
    chatInput.addEventListener("input", () => {
        chatInput.style.height = "auto";
        chatInput.style.height = (chatInput.scrollHeight) + "px";
    });

    // Send Message
    async function sendMessage() {
        const query = chatInput.value.trim();
        if (!query) return;

        // Hide welcome screen
        if (welcomeScreen) {
            welcomeScreen.style.display = "none";
        }

        // Add user message to UI
        appendUserMessage(query);

        // Clear input & reset height
        chatInput.value = "";
        chatInput.style.height = "auto";
        sendBtn.disabled = true;

        // Add spinner
        const loadingDiv = document.createElement("div");
        loadingDiv.className = "chat-loading";
        loadingDiv.id = "agent-loading";
        loadingDiv.innerHTML = `<div class="spinner"></div> <span>Discovery Agent: Starting up...</span>`;
        messageList.appendChild(loadingDiv);
        messageList.scrollTop = messageList.scrollHeight;

        try {
            const res = await fetch("/api/chat", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ message: query })
            });

            if (res.ok) {
                const data = await res.json();
                
                const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
                const loaderSpan = document.querySelector("#agent-loading span");
                
                // Local helper to append single log item
                const appendSingleLog = (log) => {
                    if (log.type === "thought") {
                        const thought = document.createElement("div");
                        thought.className = "thought-block";
                        thought.innerText = log.content;
                        messageList.appendChild(thought);
                    } else if (log.type === "tool_call") {
                        const card = renderToolCard(log);
                        messageList.appendChild(card);
                    }
                    messageList.scrollTop = messageList.scrollHeight;
                };

                // Progressive staggered rendering for new requests
                if (data.logs) {
                    for (let i = 0; i < data.logs.length; i++) {
                        const log = data.logs[i];
                        
                        // Dynamically update loader text based on active agent
                        if (i === 0 && loaderSpan) {
                            loaderSpan.innerText = "Discovery Agent: Fetching agronomic needs and competing products...";
                            await sleep(1000);
                        } else if (i === 3 && loaderSpan) {
                            loaderSpan.innerText = "Concept Validation Agent: Screening duplicates and compliance guardrails...";
                            await sleep(1000);
                        }
                        
                        appendSingleLog(log);
                        
                        // Add realistic delay per step
                        if (log.type === "thought") {
                            await sleep(1200);
                        } else {
                            await sleep(800);
                        }
                    }
                }

                // Remove spinner after progressive steps finish
                const spinner = document.getElementById("agent-loading");
                if (spinner) spinner.remove();

                // Render final response and dashboard
                appendAgentMessage(data.response, data.evaluation);

                // Set the active thread ID
                activeThreadId = data.thread_id;
                // Reload thread history to show new evaluation
                loadThreads();
            } else {
                const spinner = document.getElementById("agent-loading");
                if (spinner) spinner.remove();
                appendAgentMessage("Error: Failed to fetch evaluation details from agent service.");
            }
        } catch (err) {
            const spinner = document.getElementById("agent-loading");
            if (spinner) spinner.remove();
            appendAgentMessage("Error: Could not establish connection to agent service.");
            console.error(err);
        } finally {
            sendBtn.disabled = false;
        }
    }

    sendBtn.addEventListener("click", sendMessage);
    chatInput.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Append user message
    function appendUserMessage(text) {
        const item = document.createElement("div");
        item.className = "message-item user";
        item.innerHTML = `
            <span class="message-sender">User</span>
            <div class="message-bubble">${escapeHTML(text)}</div>
        `;
        messageList.appendChild(item);
        messageList.scrollTop = messageList.scrollHeight;
    }

    // Append agent message
    function appendAgentMessage(markdownText, evaluation = null) {
        const item = document.createElement("div");
        item.className = "message-item agent";
        
        const bubble = document.createElement("div");
        bubble.className = "message-bubble";
        bubble.innerHTML = parseSimpleMarkdown(markdownText);
        item.appendChild(bubble);
        
        // If structured evaluation dashboard is provided, append it visually
        if (evaluation && evaluation.decision !== "UNKNOWN") {
            const dashboard = renderEvaluationDashboard(evaluation);
            item.appendChild(dashboard);
        }
        
        messageList.appendChild(item);
        
        // Wait minor delay to smooth scrolling
        setTimeout(() => {
            messageList.scrollTop = messageList.scrollHeight;
        }, 50);
    }

    // Render step-by-step logs
    function renderAgentLogs(logs) {
        if (!logs) return;
        logs.forEach(log => {
            if (log.type === "thought") {
                const thought = document.createElement("div");
                thought.className = "thought-block";
                thought.innerText = log.content;
                messageList.appendChild(thought);
            } else if (log.type === "tool_call") {
                const card = renderToolCard(log);
                messageList.appendChild(card);
            }
        });
        messageList.scrollTop = messageList.scrollHeight;
    }

    // Render tool cards
    function renderToolCard(log) {
        const card = document.createElement("div");
        card.className = "tool-card";
        
        // Render headers & action
        const header = document.createElement("div");
        header.className = "tool-header";
        header.innerHTML = `
            <div class="tool-info">
                <i class="fa-solid fa-screwdriver-wrench" style="color: #495057;"></i>
                <span class="tool-name">${log.name}</span>
                <span class="tool-id">${log.id.substring(0, 20)}...</span>
            </div>
            <i class="fa-solid fa-chevron-down tool-toggle-icon"></i>
        `;
        
        header.addEventListener("click", () => {
            card.classList.toggle("open");
        });

        // Arguments table & Result panels
        const body = document.createElement("div");
        body.className = "tool-body";

        let argsHtml = `<table class="tool-args-table">`;
        for (const [key, val] of Object.entries(log.args)) {
            argsHtml += `<tr><td>${escapeHTML(key)}</td><td>${escapeHTML(String(val))}</td></tr>`;
        }
        argsHtml += `</table>`;

        const resultStr = typeof log.result === 'object' ? JSON.stringify(log.result, null, 2) : log.result;

        body.innerHTML = `
            ${argsHtml}
            <div class="tool-result-panel">
                <div class="tool-result-header">Tool Result: ${log.name}</div>
                <pre class="tool-result-content">${escapeHTML(resultStr)}</pre>
            </div>
        `;

        card.appendChild(header);
        card.appendChild(body);
        return card;
    }

    // Escape HTML Helper
    function escapeHTML(str) {
        return str.replace(/[&<>'"]/g, 
            tag => ({
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                "'": '&#39;',
                '"': '&quot;'
            }[tag] || tag)
        );
    }

    // Markdown Parser
    function parseSimpleMarkdown(markdown) {
        let html = markdown;
        
        // Escape standard HTML first
        html = escapeHTML(html);

        // Unescape backticks/headers/lists
        html = html
            // Headers
            .replace(/^### (.*$)/gim, '<h3>$1</h3>')
            .replace(/^## (.*$)/gim, '<h2>$1</h2>')
            .replace(/^# (.*$)/gim, '<h1>$1</h1>')
            // Bold
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            // Unordered list
            .replace(/^\* (.*$)/gim, '<li>$1</li>')
            .replace(/<\/li>\n<li>/g, '</li><li>');

        // Wrap list items in <ul>
        html = html.replace(/(<li>.*?<\/li>)/g, '<ul>$1</ul>');
        
        // Replace single line breaks with <br> inside paragraphs, and double breaks as paragraphs
        html = html.replace(/\n\n/g, '</p><p>').replace(/\n/g, '<br>');
        
        // Wrap total in paragraph if not already block
        if (!html.startsWith('<h') && !html.startsWith('<ul')) {
            html = '<p>' + html + '</p>';
        }

        return html;
    }
    // Render the structured visual dashboard card for evaluation results
    function renderEvaluationDashboard(evaluation) {
        const dashboard = document.createElement("div");
        dashboard.className = "evaluation-dashboard";

        let decisionClass = "decision-pass";
        if (evaluation.decision === "ESCALATE") decisionClass = "decision-escalate";
        if (evaluation.decision === "KILL") decisionClass = "decision-kill";

        // 1. Title Group & Decision Badge
        const headerHtml = `
            <div class="dashboard-header-row">
                <div class="dashboard-title-group">
                    <h3>Evaluation Dashboard</h3>
                    <p class="concept-subtitle">"${escapeHTML(evaluation.concept_desc)}"</p>
                    <div style="font-size: 0.75rem; color: var(--text-secondary); margin-top: 6px; display: flex; align-items: center; gap: 6px;">
                        <i class="fa-solid fa-microchip"></i> Engine: <span style="color: #6c5ce7; font-weight: 600;">${escapeHTML(evaluation.evaluator_source || "Ollama (Llama 3)")}</span>
                    </div>
                </div>
                <div class="decision-badge-container">
                    <span class="decision-pill ${decisionClass}">${escapeHTML(evaluation.decision)}</span>
                </div>
            </div>
        `;

        // 2. Sub-scores column
        let scoreBarsHtml = `<div class="scores-card">
            <h4><i class="fa-solid fa-chart-simple" style="color: #6c5ce7;"></i> Differentiation Sub-Scores</h4>
            <div class="score-grid">
        `;

        for (const [key, val] of Object.entries(evaluation.sub_scores)) {
            const scorePercentage = Math.round(val * 100);
            let barColorClass = "bar-green";
            if (scorePercentage < 40) barColorClass = "bar-red";
            else if (scorePercentage < 70) barColorClass = "bar-yellow";

            const label = key.replace("_", " ").replace(/\b\w/g, c => c.toUpperCase());

            scoreBarsHtml += `
                <div class="score-bar-row">
                    <div class="score-bar-label-group">
                        <span class="score-label">${label}</span>
                        <span class="score-value">${scorePercentage}%</span>
                    </div>
                    <div class="score-bar-bg">
                        <div class="score-bar-fill ${barColorClass}" style="width: ${scorePercentage}%"></div>
                    </div>
                </div>
            `;
        }
        scoreBarsHtml += `</div></div>`;

        // 3. Workspace Compliance Card
        let metaHtml = `<div class="meta-card">
            <h4><i class="fa-solid fa-shield-halved" style="color: #6c5ce7;"></i> Compliance & Workspace</h4>
            <div class="meta-item">
                <span class="meta-label">Archetype:</span>
                <span class="meta-val archetype-tag">${escapeHTML(evaluation.archetype)}</span>
            </div>
            <div class="meta-item">
                <span class="meta-label">Differentiation Index:</span>
                <span class="meta-val index-score">${evaluation.final_score.toFixed(2)}</span>
            </div>
        `;

        if (evaluation.decision === "KILL" || (evaluation.kill_filter && evaluation.kill_filter.triggered)) {
            metaHtml += `
                <div class="kill-alert-card">
                    <i class="fa-solid fa-ban" style="font-size: 1.1rem; margin-top: 2px;"></i>
                    <div class="alert-content">
                        <h5>Concept Terminated</h5>
                        <p>Triggered reasons: ${escapeHTML(evaluation.kill_filter.criteria.join(", "))}</p>
                    </div>
                </div>
            `;
        } else if (evaluation.guardrail_flags && evaluation.guardrail_flags.length > 0) {
            metaHtml += `
                <div class="guardrail-alert-card">
                    <i class="fa-solid fa-triangle-exclamation" style="font-size: 1.1rem; margin-top: 2px;"></i>
                    <div class="alert-content">
                        <h5>Guardrail Flagged</h5>
                        <p>${escapeHTML(evaluation.guardrail_flags[0].reason)}</p>
                    </div>
                </div>
            `;
        } else {
            metaHtml += `
                <div class="success-alert-card">
                    <i class="fa-solid fa-circle-check" style="font-size: 1.1rem; margin-top: 2px;"></i>
                    <div class="alert-content">
                        <h5>Concept Compliant</h5>
                        <p>No high duplicate similarity matches or regulatory blocks found.</p>
                    </div>
                </div>
            `;
        }
        metaHtml += `</div>`;

        // 4. Pain points cards
        let painHtml = `<h4><i class="fa-solid fa-bullseye" style="color: #ef4444;"></i> Matching Customer Pain Points</h4><div class="pain-points-grid">`;
        if (evaluation.pain_points && evaluation.pain_points.length > 0) {
            evaluation.pain_points.forEach(p => {
                painHtml += `
                    <div class="pain-card">
                        <div class="pain-card-header">
                            <i class="fa-solid fa-circle-exclamation pain-icon"></i>
                            <span class="pain-value-badge">€${Math.round(p.pain_value_eur_per_ha)}/ha</span>
                        </div>
                        <p class="pain-desc">${escapeHTML(p.description)}</p>
                    </div>
                `;
            });
        } else {
            painHtml += `<div class="empty-state-card">No validated customer needs matched in database.</div>`;
        }
        painHtml += `</div>`;

        // 5. Existing offers cards
        let offerHtml = `<h4><i class="fa-solid fa-layer-group" style="color: #10b981;"></i> Competitive Offerings in Region</h4><div class="offers-grid">`;
        if (evaluation.existing_offers && evaluation.existing_offers.length > 0) {
            evaluation.existing_offers.forEach(o => {
                const compsTags = o.components.map(c => `<span class="component-tag">${c}</span>`).join(" ");
                offerHtml += `
                    <div class="offer-card">
                        <div class="offer-card-header">
                            <span class="offer-name">${escapeHTML(o.name)}</span>
                            <span class="offer-score-badge">Score: ${o.score.toFixed(2)}</span>
                        </div>
                        <div class="offer-components-list">
                            ${compsTags}
                        </div>
                    </div>
                `;
            });
        } else {
            offerHtml += `<div class="empty-state-card">No pre-existing offers registered in region.</div>`;
        }
        offerHtml += `</div>`;

        // Assemble Dashboard Grid
        dashboard.innerHTML = `
            ${headerHtml}
            <div class="dashboard-row-1">
                ${scoreBarsHtml}
                ${metaHtml}
            </div>
            <div class="dashboard-row-2">
                ${painHtml}
            </div>
            <div class="dashboard-row-3">
                ${offerHtml}
            </div>
            <div class="dashboard-actions">
                <button class="action-btn btn-discard"><i class="fa-solid fa-trash"></i> Discard</button>
                <button class="action-btn btn-pivot"><i class="fa-solid fa-rotate"></i> Pivot</button>
                <button class="action-btn btn-accept"><i class="fa-solid fa-check"></i> Accept</button>
            </div>
            <div class="action-status-placeholder" style="margin-top: 10px;"></div>
        `;

        const discardBtn = dashboard.querySelector(".btn-discard");
        const pivotBtn = dashboard.querySelector(".btn-pivot");
        const acceptBtn = dashboard.querySelector(".btn-accept");
        const actionsBar = dashboard.querySelector(".dashboard-actions");
        const statusPlaceholder = dashboard.querySelector(".action-status-placeholder");

        discardBtn.addEventListener("click", () => {
            actionsBar.style.display = "none";
            statusPlaceholder.innerHTML = `
                <div class="action-status-card discarded">
                    <i class="fa-solid fa-circle-xmark"></i> Concept Discarded.
                </div>
            `;
            dashboard.style.opacity = "0.5";
        });

        acceptBtn.addEventListener("click", () => {
            actionsBar.style.display = "none";
            statusPlaceholder.innerHTML = `
                <div class="action-status-card">
                    <i class="fa-solid fa-circle-check"></i> Concept accepted and saved into Stage 3 (MVP Card Builder)!
                </div>
            `;
        });

        pivotBtn.addEventListener("click", () => {
            const chatInput = document.getElementById("chat-input");
            if (chatInput) {
                chatInput.value = `Evaluate concept: ${evaluation.concept_desc}`;
                chatInput.style.height = "auto";
                chatInput.style.height = (chatInput.scrollHeight) + "px";
                chatInput.focus();
                chatInput.scrollIntoView({ behavior: 'smooth' });
            }
        });

        return dashboard;
    }
});

// Suggestions click handler
function fillSuggestion(type) {
    const chatInput = document.getElementById("chat-input");
    if (type === 1) {
        chatInput.value = "Italian potato growers face leaf wilting and stunting. Evaluate concept: biostimulant foliar spray.";
    } else if (type === 2) {
        chatInput.value = "Spanish wheat growers face fusarium head blight grain lesions. Evaluate concept: precision spot spray application.";
    } else if (type === 3) {
        chatInput.value = "German maize growers are losing EUR 390/ha every summer because drought stress at silking stage limits kernel set. Evaluate concept: variable-rate irrigation recommendations paired with soil moisture sensors.";
    } else if (type === 4) {
        chatInput.value = "French wheat growers face Septoria tritici leaf blotch reducing active photosynthetic area and yield. Evaluate concept: biostimulant + precision leaf wetness advisory.";
    } else if (type === 5) {
        chatInput.value = "German maize growers suffer late-season European corn borer tunnelling causing lodging and harvest losses. Evaluate concept: drone-released trichogramma wasps for bio-control with carbon credit sustainability logging.";
    } else if (type === 6) {
        chatInput.value = "Spanish soybean growers face weed competition in dry fields. Evaluate concept: automated weeding robot.";
    }
    // Resize textarea
    chatInput.style.height = "auto";
    chatInput.style.height = (chatInput.scrollHeight) + "px";
    chatInput.focus();
}
