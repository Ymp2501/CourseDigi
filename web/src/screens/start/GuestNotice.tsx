import { useEffect } from 'react';
import { useSession } from '../../store/session';
import { navigate } from '../../lib/router';

/** Old link (under-18 guest mode was replaced by a parent/guardian agreement on the privacy step). */
export default function GuestNotice() {
  const session = useSession();
  useEffect(() => {
    navigate(session.status === 'guest' && session.plans.length ? '/roadmap' : '/privacy', { replace: true });
  }, [session.status, session.plans.length]);
  return null;
}
