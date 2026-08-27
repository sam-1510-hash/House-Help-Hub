// Toggle between service provider and employee help fields in signup
function toggleSignupFields() {
    const userType = document.getElementById('user_type').value;
    const serviceProviderFields = document.getElementById('service_provider_fields');
    const employeeHelpFields = document.getElementById('employee_help_fields');

    // Hide all fields first
    if (serviceProviderFields) serviceProviderFields.style.display = 'none';
    if (employeeHelpFields) employeeHelpFields.style.display = 'none';

    // Show relevant fields
    if (userType === 'service_provider' && serviceProviderFields) {
        serviceProviderFields.style.display = 'block';
    } else if (userType === 'employee_help' && employeeHelpFields) {
        employeeHelpFields.style.display = 'block';
    }
}

// Dashboard navigation
document.addEventListener('DOMContentLoaded', function() {
    // Tab navigation for login/signup
    const tabs = document.querySelectorAll('.tab');
    const authForms = document.querySelectorAll('.auth-form');

    tabs.forEach(tab => {
        tab.addEventListener('click', function() {
            const targetTab = this.getAttribute('data-tab');

            // Update active tab
            tabs.forEach(t => t.classList.remove('active'));
            this.classList.add('active');

            // Show target form
            authForms.forEach(form => {
                form.classList.remove('active');
                if (form.id === targetTab) {
                    form.classList.add('active');
                }
            });
        });
    });

    // Dashboard section navigation
    const navItems = document.querySelectorAll('.nav-item');
    const contentSections = document.querySelectorAll('.content-section');

    navItems.forEach(item => {
        item.addEventListener('click', function(e) {
            e.preventDefault();
            const targetSection = this.getAttribute('href').substring(1);

            // Update active nav item
            navItems.forEach(nav => nav.classList.remove('active'));
            this.classList.add('active');

            // Show target section
            contentSections.forEach(section => {
                section.classList.remove('active');
                if (section.id === targetSection) {
                    section.classList.add('active');
                }
            });
        });
    });

    // Auto-hide flash messages after 5 seconds
    const flashMessages = document.querySelectorAll('.flash-message');
    flashMessages.forEach(message => {
        setTimeout(() => {
            message.style.opacity = '0';
            message.style.transform = 'translateX(100%)';
            setTimeout(() => message.remove(), 300);
        }, 5000);
    });
});

// Form validation
function validateForm(form) {
    const inputs = form.querySelectorAll('input[required], select[required]');
    let isValid = true;

    inputs.forEach(input => {
        if (!input.value.trim()) {
            input.style.borderColor = '#f72585';
            isValid = false;
        } else {
            input.style.borderColor = '#e9ecef';
        }
    });

    return isValid;
}