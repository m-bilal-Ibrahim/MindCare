// ============================================================
// MindCare — "Contact us" dialog (Help page)
// The sheet unmounts when closed, so the form starts empty each time.
// ============================================================

import React from 'react';
import Sheet from '../common/Sheet';
import ContactForm from './ContactForm';

const ContactModal: React.FC<{ open: boolean; onClose: () => void }> = ({ open, onClose }) => (
  <Sheet open={open} onClose={onClose} labelledBy="contact-title">
    <ContactForm onClose={onClose} />
  </Sheet>
);

export default ContactModal;
