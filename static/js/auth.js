/**
 * Authentication JavaScript
 * Only used for login/register pages
 */

class AuthHandler {
    constructor() {
        this.init();
    }
    
    init() {
        this.setupFormValidation();
        this.setupPasswordToggle();
        this.checkAutoFocus();
    }
    
    setupFormValidation() {
        const forms = document.querySelectorAll('.auth-form');
        
        forms.forEach(form => {
            form.addEventListener('submit', (e) => {
                const inputs = form.querySelectorAll('input[required]');
                let isValid = true;
                
                inputs.forEach(input => {
                    if (!input.value.trim()) {
                        this.showInputError(input, 'This field is required');
                        isValid = false;
                    } else {
                        this.clearInputError(input);
                    }
                    
                    // Email validation
                    if (input.type === 'email' && input.value) {
                        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
                        if (!emailRegex.test(input.value)) {
                            this.showInputError(input, 'Please enter a valid email');
                            isValid = false;
                        }
                    }
                    
                    // Password strength
                    if (input.type === 'password' && input.value) {
                        if (input.value.length < 6) {
                            this.showInputError(input, 'Password must be at least 6 characters');
                            isValid = false;
                        }
                    }
                });
                
                if (!isValid) {
                    e.preventDefault();
                }
            });
        });
    }
    
    showInputError(input, message) {
        const formGroup = input.closest('.form-group');
        let errorDiv = formGroup.querySelector('.input-error');
        
        if (!errorDiv) {
            errorDiv = document.createElement('div');
            errorDiv.className = 'input-error';
            formGroup.appendChild(errorDiv);
        }
        
        errorDiv.textContent = message;
        input.classList.add('error');
    }
    
    clearInputError(input) {
        const formGroup = input.closest('.form-group');
        const errorDiv = formGroup.querySelector('.input-error');
        
        if (errorDiv) {
            errorDiv.remove();
        }
        
        input.classList.remove('error');
    }
    
    setupPasswordToggle() {
        const passwordInputs = document.querySelectorAll('input[type="password"]');
        
        passwordInputs.forEach(input => {
            const toggleBtn = document.createElement('button');
            toggleBtn.type = 'button';
            toggleBtn.className = 'password-toggle';
            toggleBtn.innerHTML = '<i class="fas fa-eye"></i>';
            
            const formGroup = input.closest('.form-group');
            formGroup.appendChild(toggleBtn);
            
            toggleBtn.addEventListener('click', () => {
                const type = input.type === 'password' ? 'text' : 'password';
                input.type = type;
                toggleBtn.innerHTML = type === 'password' ? 
                    '<i class="fas fa-eye"></i>' : 
                    '<i class="fas fa-eye-slash"></i>';
            });
        });
    }
    
    checkAutoFocus() {
        const firstInput = document.querySelector('.form-control');
        if (firstInput) {
            firstInput.focus();
        }
    }
}

// Initialize when page loads
document.addEventListener('DOMContentLoaded', () => {
    if (document.querySelector('.auth-page')) {
        window.authHandler = new AuthHandler();
    }
});