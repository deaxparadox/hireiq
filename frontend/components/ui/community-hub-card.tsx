'use client';

import * as React from 'react';
import { motion } from 'framer-motion';
import { Book, Check, Copy } from 'lucide-react';

import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Progress } from '@/components/ui/progress';
import { Separator } from '@/components/ui/separator';
import { cn } from '@/lib/utils';

interface CommunityHubCardProps {
  title: string;
  subtitle: string;
  memberCount: number;
  members: {
    src: string;
    alt: string;
    fallback: string;
  }[];
  inviteLink: string;
  currentBook: {
    title: string;
    progress: number;
  };
  upcomingBooks: {
    title: string;
    author: string;
  }[];
  className?: string;
}

export function CommunityHubCard({
  title,
  subtitle,
  memberCount,
  members,
  inviteLink,
  currentBook,
  upcomingBooks,
  className,
}: CommunityHubCardProps) {
  const [hasCopied, setHasCopied] = React.useState(false);

  const copyToClipboard = () => {
    navigator.clipboard.writeText(inviteLink).then(() => {
      setHasCopied(true);
      setTimeout(() => setHasCopied(false), 2000);
    });
  };

  const cardVariants = {
    hidden: { opacity: 0, y: 20 },
    visible: {
      opacity: 1,
      y: 0,
      transition: {
        duration: 0.5,
        staggerChildren: 0.1,
      },
    },
  };

  const itemVariants = {
    hidden: { opacity: 0, y: 10 },
    visible: { opacity: 1, y: 0 },
  };

  return (
    <motion.div
      initial="hidden"
      animate="visible"
      variants={cardVariants}
      className="mx-auto w-full max-w-2xl"
    >
      <Card className={cn('overflow-hidden border-2', className)}>
        <CardHeader className="p-6 text-center">
          <motion.h1 variants={itemVariants} className="text-2xl font-bold tracking-tight">
            {title}
          </motion.h1>
          <motion.p variants={itemVariants} className="text-sm text-muted-foreground">
            {subtitle}
          </motion.p>
          <motion.div variants={itemVariants} className="my-4 flex justify-center -space-x-2">
            {members.map((member, index) => (
              <Avatar key={index} className="border-2 border-background">
                <AvatarImage src={member.src} alt={member.alt} />
                <AvatarFallback>{member.fallback}</AvatarFallback>
              </Avatar>
            ))}
          </motion.div>
          <motion.p variants={itemVariants} className="text-sm font-medium">
            Current Members: {memberCount.toLocaleString()}
          </motion.p>
        </CardHeader>

        <CardContent className="space-y-6 p-6">
          <Separator />

          <motion.div variants={itemVariants} className="space-y-3">
            <h2 className="font-semibold">Expand Your Bookshelf</h2>
            <p className="text-sm text-muted-foreground">
              Invite bibliophiles to join our book club and discover new worlds together!
            </p>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input value={inviteLink} readOnly className="flex-grow" aria-label="Invite Link" />
              <Button onClick={copyToClipboard} className="w-full sm:w-auto">
                {hasCopied ? <Check className="mr-2 h-4 w-4" /> : <Copy className="mr-2 h-4 w-4" />}
                {hasCopied ? 'Copied!' : 'Copy Invite Link'}
              </Button>
            </div>
            <p className="text-xs text-muted-foreground">
              Get a free bestseller for every friend who joins!
            </p>
          </motion.div>

          <Separator />

          <motion.div variants={itemVariants} className="space-y-3">
            <h2 className="font-semibold">Current Book Progress</h2>
            <div className="relative w-full">
              <Progress value={currentBook.progress} className="h-2" />
              <motion.div
                className="absolute top-0 h-2 rounded-full bg-primary"
                initial={{ width: 0 }}
                animate={{ width: `${currentBook.progress}%` }}
                transition={{ duration: 1, ease: 'easeInOut' }}
              />
            </div>
            <div className="flex justify-between text-sm">
              <span className="font-medium text-foreground">{currentBook.title}</span>
              <span className="text-muted-foreground">Club average: {currentBook.progress}% complete</span>
            </div>
          </motion.div>

          <Separator />

          <motion.div variants={itemVariants} className="space-y-4">
            <h2 className="font-semibold">Upcoming Books</h2>
            <ul className="space-y-3">
              {upcomingBooks.map((book, index) => (
                <motion.li
                  key={index}
                  variants={itemVariants}
                  className="flex items-center gap-3 text-sm"
                >
                  <div className="rounded-md bg-muted p-1.5">
                    <Book className="h-4 w-4 text-muted-foreground" />
                  </div>
                  <span>
                    <span className="font-medium text-foreground">"{book.title}"</span> by {book.author}
                  </span>
                </motion.li>
              ))}
            </ul>
          </motion.div>
        </CardContent>
      </Card>
    </motion.div>
  );
}

export type { CommunityHubCardProps };
