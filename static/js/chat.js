/**
 * Sundaram AMC Chatbot - Chat Functionality
 * This file ONLY contains chat-related JavaScript
 */

class Chatbot {
    constructor() {
        this.apiBase = window.location.origin;
        this.messagesContainer = document.getElementById('messagesContainer');
        this.userInput = document.getElementById('userInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.typingIndicator = document.getElementById('typingIndicator');
        this.currentUser = userInfo || {};
        
        this.init();
    }
    
    init() {
        this.setupEventListeners();
        this.loadUserData();
        this.showWelcomeMessage();
        this.loadRecentChats();
    }
    
    setupEventListeners() {
        // Send message
        this.sendBtn.addEventListener('click', () => this.sendMessage());
        
        // Enter key to send
        this.userInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });
        
        // Clear chat
        document.getElementById('clearChat').addEventListener('click', () => this.clearChat());
        
        // Voice input
        document.getElementById('voiceBtn').addEventListener('click', () => this.toggleVoiceInput());
        
        // Theme toggle
        document.getElementById('toggleTheme').addEventListener('click', () => this.toggleTheme());
        
        // Calculator tabs
        document.querySelectorAll('.calc-tab').forEach(tab => {
            tab.addEventListener('click', () => this.switchCalculatorTab(tab));
        });
        
        // User dropdown
        const userMenu = document.getElementById('userMenu');
        const dropdownMenu = document.getElementById('dropdownMenu');
        if (userMenu && dropdownMenu) {
            userMenu.addEventListener('click', (e) => {
                e.stopPropagation();
                dropdownMenu.classList.toggle('show');
            });
            
            // Close dropdown when clicking outside
            document.addEventListener('click', () => {
                dropdownMenu.classList.remove('show');
            });
        }
    }
    
    showWelcomeMessage() {
        const welcomeMsg = {
            type: 'bot',
            content: `👋 **Welcome back, ${this.currentUser.fullName || this.currentUser.username}!**\n\nI'm your Sundaram AMC AI Assistant. How can I help you with your investments today?`,
            time: this.getCurrentTime()
        };
        this.addMessage(welcomeMsg);
    }
    
    async sendMessage() {
        const message = this.userInput.value.trim();
        
        if (!message) {
            this.showError('Please enter a message');
            return;
        }
        
        // Add user message
        this.addMessage({
            type: 'user',
            content: message,
            time: this.getCurrentTime()
        });
        
        // Clear input
        this.userInput.value = '';
        
        // Show typing indicator
        this.showTyping();
        
        try {
            const response = await fetch(`${this.apiBase}/api/chat`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${this.getToken()}`
                },
                body: JSON.stringify({ message: message })
            });
            
            if (response.status === 401) {
                // Unauthorized - redirect to login
                window.location.href = '/login';
                return;
            }
            
            const data = await response.json();
            
            // Hide typing indicator
            this.hideTyping();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }
            
            // Add bot response
            this.addMessage({
                type: 'bot',
                content: data.response,
                time: this.getCurrentTime()
            });
            
            // Reload recent chats
            this.loadRecentChats();
            
        } catch (error) {
            this.hideTyping();
            this.showError('Network error. Please check your connection.');
            console.error('Error:', error);
        }
    }
    
    addMessage(message) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${message.type}`;
        
        const avatar = document.createElement('div');
        avatar.className = 'message-avatar';
        avatar.innerHTML = message.type === 'user' ? 
            `<i class="fas fa-user"></i>` : 
            `<i class="fas fa-robot"></i>`;
        
        const content = document.createElement('div');
        content.className = 'message-content';
        
        // Format content
        let formattedContent = message.content
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\n/g, '<br>');
        
        content.innerHTML = formattedContent;
        
        const time = document.createElement('div');
        time.className = 'message-time';
        time.textContent = message.time;
        
        content.appendChild(time);
        messageDiv.appendChild(avatar);
        messageDiv.appendChild(content);
        
        this.messagesContainer.appendChild(messageDiv);
        this.scrollToBottom();
    }
    
    async loadRecentChats() {
        try {
            const response = await fetch(`${this.apiBase}/api/conversations/recent`, {
                headers: {
                    'Authorization': `Bearer ${this.getToken()}`
                }
            });
            
            if (response.ok) {
                const data = await response.json();
                this.displayRecentChats(data.conversations);
            }
        } catch (error) {
            console.error('Error loading recent chats:', error);
        }
    }
    
    displayRecentChats(conversations) {
        const container = document.getElementById('recentChats');
        if (!container) return;
        
        container.innerHTML = '';
        
        conversations.forEach(chat => {
            const chatItem = document.createElement('div');
            chatItem.className = 'chat-item';
            chatItem.innerHTML = `
                <div class="chat-query">${chat.user_query.substring(0, 30)}...</div>
                <div class="chat-time">${new Date(chat.timestamp).toLocaleTimeString()}</div>
            `;
            chatItem.addEventListener('click', () => {
                this.userInput.value = chat.user_query;
                this.sendMessage();
            });
            container.appendChild(chatItem);
        });
    }
    
    calculateSIP() {
        const amount = document.getElementById('sipAmount').value;
        const years = document.getElementById('sipYears').value;
        const rate = document.getElementById('sipReturn').value;
        
        if (!amount || !years || !rate) {
            this.showError('Please fill all fields');
            return;
        }
        
        // Send calculation to backend
        this.userInput.value = `Calculate SIP for ${amount} monthly for ${years} years at ${rate}%`;
        this.sendMessage();
    }
    
    toggleVoiceInput() {
        if (!('webkitSpeechRecognition' in window)) {
            this.showError('Voice input not supported in your browser');
            return;
        }
        
        const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
        const recognition = new SpeechRecognition();
        
        recognition.onresult = (event) => {
            const transcript = event.results[0][0].transcript;
            this.userInput.value = transcript;
        };
        
        recognition.start();
    }
    
    toggleTheme() {
        document.body.classList.toggle('dark-mode');
        localStorage.setItem('theme', document.body.classList.contains('dark-mode') ? 'dark' : 'light');
    }
    
    clearChat() {
        if (confirm('Clear all chat messages?')) {
            this.messagesContainer.innerHTML = '';
            this.showWelcomeMessage();
        }
    }
    
    switchCalculatorTab(clickedTab) {
        document.querySelectorAll('.calc-tab').forEach(tab => {
            tab.classList.remove('active');
        });
        clickedTab.classList.add('active');
        
        // Show corresponding form
        const type = clickedTab.getAttribute('data-type');
        document.getElementById('sipForm').style.display = type === 'sip' ? 'block' : 'none';
        document.getElementById('lumpsumForm').style.display = type === 'lumpsum' ? 'block' : 'none';
    }
    
    getToken() {
        // Get authentication token from cookie or localStorage
        return localStorage.getItem('token') || '';
    }
    
    getCurrentTime() {
        return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    }
    
    showTyping() {
        this.typingIndicator.style.display = 'flex';
        this.scrollToBottom();
    }
    
    hideTyping() {
        this.typingIndicator.style.display = 'none';
    }
    
    scrollToBottom() {
        this.messagesContainer.scrollTop = this.messagesContainer.scrollHeight;
    }
    
    showError(message) {
        alert(message); // You can replace with a better error display
    }
}

// Global function for quick buttons
function sendQuickQuery(query) {
    if (window.chatbot) {
        window.chatbot.userInput.value = query;
        window.chatbot.sendMessage();
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', () => {
    window.chatbot = new Chatbot();
});