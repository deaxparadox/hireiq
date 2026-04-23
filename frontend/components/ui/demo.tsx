import { CommunityHubCard } from '@/components/ui/community-hub-card';

const communityData = {
  title: 'Readers Unite',
  subtitle: 'Your gateway to literary adventures',
  memberCount: 1234,
  members: [
    {
      src: 'https://images.unsplash.com/photo-1494790108377-be9c29b29330?auto=format&fit=crop&w=160&q=80',
      alt: 'Member 1',
      fallback: 'M1',
    },
    {
      src: 'https://images.unsplash.com/photo-1500648767791-00dcc994a43e?auto=format&fit=crop&w=160&q=80',
      alt: 'Member 2',
      fallback: 'M2',
    },
    {
      src: 'https://images.unsplash.com/photo-1517841905240-472988babdf9?auto=format&fit=crop&w=160&q=80',
      alt: 'Member 3',
      fallback: 'M3',
    },
    {
      src: 'https://images.unsplash.com/photo-1506794778202-cad84cf45f1d?auto=format&fit=crop&w=160&q=80',
      alt: 'Member 4',
      fallback: 'M4',
    },
  ],
  inviteLink: 'https://readersunite.com/invite/Bk7LA3G',
  currentBook: {
    title: 'The Great Gatsby',
    progress: 65,
  },
  upcomingBooks: [
    { title: 'To Kill a Mockingbird', author: 'Harper Lee' },
    { title: '1984', author: 'George Orwell' },
    { title: 'Pride and Prejudice', author: 'Jane Austen' },
  ],
};

export default function CommunityHubCardDemo() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4 md:p-8">
      <CommunityHubCard
        title={communityData.title}
        subtitle={communityData.subtitle}
        memberCount={communityData.memberCount}
        members={communityData.members}
        inviteLink={communityData.inviteLink}
        currentBook={communityData.currentBook}
        upcomingBooks={communityData.upcomingBooks}
      />
    </div>
  );
}
