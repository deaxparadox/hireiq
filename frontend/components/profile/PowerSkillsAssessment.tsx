// frontend/components/profile/PowerSkillsAssessment.tsx
// Quick assessment to determine power skills through scenario-based questions

import React, { useState } from 'react';
import { ArrowLeftIcon, ArrowRightIcon } from '@heroicons/react/24/outline';

interface AssessmentResults {
  communication_style: string;
  teamwork_leadership: string;
  adaptability_creativity: string;
  personality_type: string;
}

interface PowerSkillsAssessmentProps {
  onComplete: (results: AssessmentResults) => void;
  onCancel: () => void;
}

// Assessment questions grouped by skill
const ASSESSMENT_QUESTIONS = [
  // Communication Style (Q1-3)
  {
    id: 'comm_1',
    skill: 'communication',
    question: 'When sharing an idea with your team, you prefer to:',
    options: [
      { value: 'direct', label: 'Get straight to the point with clear facts' },
      { value: 'collaborative', label: 'Discuss and gather input from everyone' },
      { value: 'visual', label: 'Use diagrams, demos, or visual aids' },
      { value: 'written', label: 'Write it up in detail first' }
    ]
  },
  {
    id: 'comm_2',
    skill: 'communication',
    question: 'In a disagreement at work, you typically:',
    options: [
      { value: 'direct', label: 'Address it head-on with honesty' },
      { value: 'diplomatic', label: 'Find common ground first' },
      { value: 'analytical', label: 'Present data to support your view' },
      { value: 'empathetic', label: 'Listen and understand their perspective' }
    ]
  },
  {
    id: 'comm_3',
    skill: 'communication',
    question: 'Your emails and messages tend to be:',
    options: [
      { value: 'concise', label: 'Short and to the point' },
      { value: 'detailed', label: 'Thorough with all context' },
      { value: 'friendly', label: 'Warm with personal touches' },
      { value: 'structured', label: 'Well-organized with bullet points' }
    ]
  },
  // Teamwork & Leadership (Q4-6)
  {
    id: 'team_1',
    skill: 'teamwork',
    question: 'In a team project, you naturally tend to:',
    options: [
      { value: 'leader', label: 'Take charge and organize the work' },
      { value: 'collaborator', label: 'Connect people and facilitate discussion' },
      { value: 'specialist', label: 'Focus deeply on your area of expertise' },
      { value: 'supporter', label: 'Help wherever needed and keep morale up' }
    ]
  },
  {
    id: 'team_2',
    skill: 'teamwork',
    question: 'When leading a team, your style is:',
    options: [
      { value: 'directive', label: 'Set clear goals and expectations' },
      { value: 'coaching', label: 'Mentor and develop team members' },
      { value: 'democratic', label: 'Make decisions together as a group' },
      { value: 'hands-off', label: 'Trust the team and step back' }
    ]
  },
  {
    id: 'team_3',
    skill: 'teamwork',
    question: 'You feel most energized when:',
    options: [
      { value: 'leading', label: 'Driving initiatives and seeing results' },
      { value: 'collaborating', label: 'Brainstorming with a diverse group' },
      { value: 'solo', label: 'Working independently on complex problems' },
      { value: 'mentoring', label: 'Helping others grow and succeed' }
    ]
  },
  // Adaptability & Creativity (Q7-9)
  {
    id: 'adapt_1',
    skill: 'adaptability',
    question: 'When faced with unexpected changes, you:',
    options: [
      { value: 'embrace', label: 'See it as an opportunity to improve' },
      { value: 'analyze', label: 'Assess the impact before reacting' },
      { value: 'adapt', label: 'Quickly adjust your plans' },
      { value: 'stabilize', label: 'Focus on maintaining what works' }
    ]
  },
  {
    id: 'adapt_2',
    skill: 'adaptability',
    question: 'Your approach to solving problems is:',
    options: [
      { value: 'creative', label: 'Think outside the box, try new approaches' },
      { value: 'systematic', label: 'Follow a proven methodology' },
      { value: 'collaborative', label: 'Gather diverse perspectives' },
      { value: 'research', label: 'Study similar problems and solutions' }
    ]
  },
  {
    id: 'adapt_3',
    skill: 'adaptability',
    question: 'When learning new technologies or skills:',
    options: [
      { value: 'dive_in', label: 'Jump in and learn by doing' },
      { value: 'structured', label: 'Take courses or follow tutorials' },
      { value: 'explore', label: 'Experiment and explore on your own' },
      { value: 'mentor', label: 'Learn from someone experienced' }
    ]
  },
  // Personality Type (Q10-12)
  {
    id: 'pers_1',
    skill: 'personality',
    question: 'After a long day, you recharge by:',
    options: [
      { value: 'social', label: 'Spending time with friends or colleagues' },
      { value: 'solo', label: 'Having quiet time alone' },
      { value: 'active', label: 'Doing something active or creative' },
      { value: 'relax', label: 'Relaxing with entertainment or hobbies' }
    ]
  },
  {
    id: 'pers_2',
    skill: 'personality',
    question: 'When making decisions, you rely more on:',
    options: [
      { value: 'logic', label: 'Logic and objective analysis' },
      { value: 'intuition', label: 'Gut feeling and intuition' },
      { value: 'values', label: 'Personal values and impact on others' },
      { value: 'data', label: 'Data and evidence' }
    ]
  },
  {
    id: 'pers_3',
    skill: 'personality',
    question: 'You prefer environments that are:',
    options: [
      { value: 'structured', label: 'Organized with clear processes' },
      { value: 'flexible', label: 'Flexible and spontaneous' },
      { value: 'innovative', label: 'Fast-paced and innovative' },
      { value: 'stable', label: 'Stable and predictable' }
    ]
  }
];

// Mapping functions to convert answers to skill descriptions
const mapCommunicationStyle = (answers: string[]): string => {
  const counts: Record<string, number> = {};
  answers.forEach(a => { counts[a] = (counts[a] || 0) + 1; });

  const dominant = Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0];

  const styles: Record<string, string> = {
    direct: 'Direct and clear communicator who values efficiency',
    concise: 'Concise and focused, gets to the point quickly',
    collaborative: 'Collaborative communicator who values team input',
    diplomatic: 'Diplomatic and tactful in discussions',
    visual: 'Visual communicator who uses demonstrations effectively',
    analytical: 'Analytical communicator backed by data',
    detailed: 'Thorough communicator who provides full context',
    written: 'Strong written communicator with attention to detail',
    friendly: 'Warm and approachable communication style',
    empathetic: 'Empathetic listener who understands others',
    structured: 'Structured and organized in communication'
  };

  return styles[dominant] || 'Clear and effective communicator';
};

const mapTeamworkLeadership = (answers: string[]): string => {
  const counts: Record<string, number> = {};
  answers.forEach(a => { counts[a] = (counts[a] || 0) + 1; });

  const dominant = Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0];

  const styles: Record<string, string> = {
    leader: 'Natural leader who takes initiative',
    directive: 'Goal-oriented leader with clear direction',
    leading: 'Drives results and leads by example',
    collaborator: 'Collaborative team player who connects people',
    democratic: 'Inclusive leader who values team input',
    collaborating: 'Thrives in collaborative environments',
    specialist: 'Deep expertise contributor',
    coaching: 'Coach and mentor who develops others',
    mentoring: 'Enjoys mentoring and growing talent',
    supporter: 'Supportive team member who maintains morale',
    'hands-off': 'Trusting leader who empowers autonomy',
    solo: 'Independent contributor with deep focus'
  };

  return styles[dominant] || 'Effective team player and collaborator';
};

const mapAdaptabilityCreativity = (answers: string[]): string => {
  const counts: Record<string, number> = {};
  answers.forEach(a => { counts[a] = (counts[a] || 0) + 1; });

  const dominant = Object.entries(counts).sort((a, b) => b[1] - a[1])[0]?.[0];

  const styles: Record<string, string> = {
    embrace: 'Embraces change as an opportunity',
    adapt: 'Quick to adapt and pivot when needed',
    dive_in: 'Fast learner who dives right in',
    creative: 'Creative problem solver with innovative ideas',
    explore: 'Curious explorer who experiments freely',
    analyze: 'Thoughtful analyzer who assesses before acting',
    systematic: 'Systematic approach to problem solving',
    structured: 'Structured learner with methodical approach',
    research: 'Research-driven with evidence-based solutions',
    collaborative: 'Collaborative problem solver',
    mentor: 'Learns effectively through mentorship',
    stabilize: 'Stabilizing force who maintains what works'
  };

  return styles[dominant] || 'Adaptable and creative problem solver';
};

const mapPersonalityType = (answers: string[]): string => {
  // Simplified personality mapping
  const traits: string[] = [];

  // Introvert vs Extrovert
  if (answers.includes('social') || answers.includes('active')) {
    traits.push('Extroverted');
  } else {
    traits.push('Introverted');
  }

  // Thinking vs Feeling
  if (answers.includes('logic') || answers.includes('data')) {
    traits.push('Analytical');
  } else if (answers.includes('values') || answers.includes('intuition')) {
    traits.push('Intuitive');
  }

  // Structured vs Flexible
  if (answers.includes('structured') || answers.includes('stable')) {
    traits.push('Organized');
  } else if (answers.includes('flexible') || answers.includes('innovative')) {
    traits.push('Flexible');
  }

  return traits.join(', ') || 'Balanced and adaptable personality';
};

const PowerSkillsAssessment: React.FC<PowerSkillsAssessmentProps> = ({ onComplete, onCancel }) => {
  const [currentQuestion, setCurrentQuestion] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});

  const question = ASSESSMENT_QUESTIONS[currentQuestion];
  const totalQuestions = ASSESSMENT_QUESTIONS.length;
  const progress = ((currentQuestion + 1) / totalQuestions) * 100;

  const handleAnswer = (value: string) => {
    setAnswers(prev => ({ ...prev, [question.id]: value }));

    // Auto-advance after short delay
    setTimeout(() => {
      if (currentQuestion < totalQuestions - 1) {
        setCurrentQuestion(prev => prev + 1);
      }
    }, 300);
  };

  const handlePrevious = () => {
    if (currentQuestion > 0) {
      setCurrentQuestion(prev => prev - 1);
    }
  };

  const handleNext = () => {
    if (currentQuestion < totalQuestions - 1) {
      setCurrentQuestion(prev => prev + 1);
    }
  };

  const handleComplete = () => {
    // Group answers by skill
    const commAnswers = ASSESSMENT_QUESTIONS
      .filter(q => q.skill === 'communication')
      .map(q => answers[q.id])
      .filter(Boolean);

    const teamAnswers = ASSESSMENT_QUESTIONS
      .filter(q => q.skill === 'teamwork')
      .map(q => answers[q.id])
      .filter(Boolean);

    const adaptAnswers = ASSESSMENT_QUESTIONS
      .filter(q => q.skill === 'adaptability')
      .map(q => answers[q.id])
      .filter(Boolean);

    const persAnswers = ASSESSMENT_QUESTIONS
      .filter(q => q.skill === 'personality')
      .map(q => answers[q.id])
      .filter(Boolean);

    const results: AssessmentResults = {
      communication_style: mapCommunicationStyle(commAnswers),
      teamwork_leadership: mapTeamworkLeadership(teamAnswers),
      adaptability_creativity: mapAdaptabilityCreativity(adaptAnswers),
      personality_type: mapPersonalityType(persAnswers)
    };

    onComplete(results);
  };

  const isLastQuestion = currentQuestion === totalQuestions - 1;
  const allAnswered = Object.keys(answers).length === totalQuestions;
  const currentAnswered = answers[question.id];

  return (
    <div className="flex flex-col h-full">
      {/* Header */}
      <div className="mb-6">
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-lg font-semibold text-[var(--color-text-primary)]">Power Skills Assessment</h3>
          <span className="text-sm text-[var(--color-text-muted)]">
            Question {currentQuestion + 1} of {totalQuestions}
          </span>
        </div>

        {/* Progress bar */}
        <div className="w-full h-2 bg-[var(--color-border)] rounded-full overflow-hidden">
          <div
            className="h-full bg-[var(--color-accent)] transition-all duration-300"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      {/* Question */}
      <div className="flex-1">
        <p className="text-base text-[var(--color-text-secondary)] mb-6">{question.question}</p>

        <div className="space-y-3">
          {question.options.map((option) => (
            <button
              key={option.value}
              onClick={() => handleAnswer(option.value)}
              className={`w-full text-left px-4 py-3 rounded-lg border-2 transition-all duration-200 ${
                answers[question.id] === option.value
                  ? 'border-[var(--color-accent)] bg-[var(--color-accent-subtle)] text-[var(--color-accent)]'
                  : 'border-[var(--color-border)] hover:border-[var(--color-accent-light)] hover:bg-[var(--color-background)]'
              }`}
            >
              <span className="text-sm">{option.label}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Navigation */}
      <div className="flex items-center justify-between mt-8 pt-4 border-t border-[var(--color-border)]">
        <button
          onClick={onCancel}
          className="px-4 py-2 text-sm text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)]"
>
          Cancel
        </button>

        <div className="flex items-center gap-3">
          <button
            onClick={handlePrevious}
            disabled={currentQuestion === 0}
            className="flex items-center gap-1 px-4 py-2 text-sm text-[var(--color-text-secondary)] hover:text-[var(--color-text-primary)] disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <ArrowLeftIcon className="w-4 h-4" />
            Previous
          </button>

          {isLastQuestion ? (
            <button
              onClick={handleComplete}
              disabled={!allAnswered}
              className="px-6 py-2 bg-[var(--color-accent)] text-white rounded-lg text-sm font-medium hover:bg-[var(--color-accent-hover)] disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Complete
            </button>
          ) : (
            <button
              onClick={handleNext}
              disabled={!currentAnswered}
              className="flex items-center gap-1 px-4 py-2 text-sm text-[var(--color-accent)] hover:text-[var(--color-accent-hover)] disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Next
              <ArrowRightIcon className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

export default PowerSkillsAssessment;
